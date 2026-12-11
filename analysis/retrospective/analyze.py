"""Compare archived protein-image predictions with structural and sequence controls."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import tempfile

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from huggingface_hub import HfApi, HfFileSystem
from scipy.optimize import linear_sum_assignment
from scipy.stats import binomtest
from sklearn.tree import DecisionTreeClassifier


DATASETS = {
    "general": ("forcegen_image_QA.hf", "46da48bcb8d82ddad8d0e4ad4e86b235ee0e35e8", 7024),
    "silk": ("spidrion_image_QA.hf", "f92d10ed93e863aeb17d77f29d46099bee3f304b", 2177),
}
QUESTIONS = {
    "helix_presence": "Does this protein contain alpha-helix?",
    "sheet_presence": "Does this protein contain beta-sheet?",
    "coil_presence": "Does this protein contain coil?",
    "structure": "Which secondary structure is most prevalent?",
    "stability": "Is the protein predicted to be stable (instability index ≤ 40)?",
    "hydrophobicity": "Is the protein hydrophobic (GRAVY > 0)?",
    "pI": "Is the protein acidic (pI < 7) or basic (pI > 7)?",
}
CLASSES = {"stability": ("yes", "no"), "hydrophobicity": ("yes", "no"), "pI": ("acidic", "basic")}
VIEWS = {"front", "side", "top", "isometric", "rand1", "rand2", "rand3", "rand4"}
PROFILES = {"general_only": "general", "spider_only": "silk", "spider_staged": "silk"}
BENCHMARK_COMMIT = "22459034f7308c3d390ddd67dd239f40c63fd38c"


def read_dataset(domain, cache):
    name, revision, count = DATASETS[domain]
    local = cache / f"{name}-{revision}.parquet"
    if not local.exists() or not set(QUESTIONS).issubset(pq.read_schema(local).names):
        repo = f"lamm-mit/{name}"
        info = HfApi(token=False).dataset_info(repo, revision=revision)
        shards = sorted(f.rfilename for f in info.siblings if f.rfilename.endswith(".parquet"))
        columns = ["protein_name", "sequence", "length", "alpha_frac", "beta_frac", "views",
                   "image_names", "questions", "answers"]

        def read_shard(shard):
            path = f"datasets/{repo}@{revision}/{shard}"
            with HfFileSystem(token=False).open(path, "rb", block_size=150_000) as stream:
                parquet = pq.ParquetFile(stream)
                rows = parquet.read(columns=columns).to_pylist()
                byte_column = next(i for i in range(len(parquet.schema))
                                   if parquet.schema.column(i).path.startswith("images.")
                                   and parquet.schema.column(i).path.endswith(".bytes"))
                chunks = [parquet.metadata.row_group(i).column(byte_column)
                          for i in range(parquet.num_row_groups)]
                if any(c.statistics.null_count != 0 for c in chunks):
                    raise ValueError(f"Missing image payload in {shard}")
                if sum(c.num_values for c in chunks) != sum(len(row["views"]) for row in rows):
                    raise ValueError(f"Image payload and view counts differ in {shard}")
                return rows

        records = []
        with ThreadPoolExecutor(max_workers=5) as pool:
            for rows in pool.map(read_shard, shards):
                for row in rows:
                    labels = dict(zip(row.pop("questions"), row.pop("answers"), strict=True))
                    views = row.pop("views")
                    names = row.pop("image_names")
                    if len(labels) != 7 or len(views) != len(names):
                        raise ValueError(f"Malformed QA or view metadata for {row['protein_name']}")
                    row["has_eight_views"] = len(views) == 8 and set(views) == VIEWS
                    row["sequence"] = "".join(row["sequence"].split()).upper()
                    if not row["sequence"]:
                        raise ValueError(f"Empty sequence for {row['protein_name']}")
                    row.update({task: labels[question].strip().lower()
                                for task, question in QUESTIONS.items()})
                    records.append(row)
        pd.DataFrame(records).to_parquet(local, index=False)
    frame = pd.read_parquet(local).set_index("protein_name", verify_integrity=True).sort_index()
    if len(frame) != count or frame[["alpha_frac", "beta_frac", "length"]].isna().any().any():
        raise ValueError(f"Unexpected size or missing structural fields in {domain}")
    return frame


def read_test(benchmark, profile, dataset):
    ids = pd.read_csv(benchmark / "data/splits" / f"{profile}_test_ids.csv")["protein_name"]
    records = pd.read_csv(benchmark / "data/evaluations" / f"{profile}_fine_tuned.csv")
    if not ids.is_unique or set(records.protein_name) != set(ids):
        raise ValueError(f"Test IDs and predictions disagree in {profile}")
    test = dataset.loc[sorted(ids)].copy()
    for task in QUESTIONS:
        answers = records.loc[records.question == QUESTIONS[task]].set_index("protein_name")
        if not answers.index.is_unique:
            raise ValueError(f"Duplicate {task} responses in {profile}")
        answers = answers.loc[test.index]
        if not answers.gold.str.strip().str.lower().equals(test[task]):
            raise ValueError(f"Gold labels differ for {task} in {profile}")
        test[f"pred_{task}"] = answers.pred.fillna("").str.strip().str.lower().str.rstrip(" .!?;,。！？；，")
    return test


def training_similarity(test, train_sequences, cache, threads):
    """Highest identity of a qualifying MMseqs2 hit, supplemented by exact full strings."""
    exact = test.sequence.isin(set(train_sequences))
    identity = pd.Series(np.nan, index=test.index, name="max_detected_identity")
    with tempfile.TemporaryDirectory(dir=cache) as temp:
        path = Path(temp)
        query = path / "test.fa"
        target = path / "train.fa"
        output = path / "alignments.tsv"
        query.write_text("".join(f">{pid}\n{seq}\n" for pid, seq in test.sequence.items()))
        target.write_text("".join(f">t{i}\n{seq}\n" for i, seq in enumerate(train_sequences)))
        subprocess.run([
            "mmseqs", "easy-search", str(query), str(target), str(output), str(path / "work"),
            "--threads", str(threads), "-s", "7.5", "-e", "0.001", "-c", "0.8",
            "--cov-mode", "0", "--min-seq-id", "0.30", "--alignment-mode", "3", "-a", "1",
            "--max-seqs", str(len(train_sequences)), "--format-output", "query,nident,alnlen,qcov,tcov",
            "-v", "1",
        ], check=True)
        if output.stat().st_size:
            hits = pd.read_csv(output, sep="\t", names=["protein_name", "nident", "alnlen", "qcov", "tcov"])
            hits["identity"] = hits.nident / hits.alnlen
            if (hits.nident <= 0).any() or (hits.nident > hits.alnlen).any():
                raise ValueError("Invalid identical-residue counts in MMseqs2 backtraces")
            hits = hits.loc[(hits.identity >= 0.30) & (hits.qcov >= 0.80) & (hits.tcov >= 0.80)]
            identity.update(hits.groupby("protein_name").identity.max())
    identity.loc[exact] = 1.0
    return pd.DataFrame({"exact_full_sequence": exact, "max_detected_identity": identity})


def metrics(reference, prediction, task):
    values = np.asarray(reference)
    correct = values == np.asarray(prediction)
    positive, negative = CLASSES[task]
    if not set(values) <= {positive, negative}:
        raise ValueError(f"Unexpected reference class in {task}")
    scores = {}
    for key, label in (("positive", positive), ("negative", negative)):
        selected = correct[values == label]
        scores[f"{key}_n"] = len(selected)
        scores[f"{key}_recall"] = selected.mean() if len(selected) else np.nan
    scores["accuracy"] = correct.mean() if len(correct) else np.nan
    scores["balanced_accuracy"] = (scores["positive_recall"] + scores["negative_recall"]) / 2
    return scores


def bootstrap_difference(reference, model, comparator, seed=2456, replicates=10000):
    """Pointwise paired, reference-class-stratified interval for a BA difference."""
    reference = np.asarray(reference)
    delta = (np.asarray(model) == reference).astype(int) - (np.asarray(comparator) == reference).astype(int)
    rng = np.random.default_rng(seed)
    estimates = np.zeros(replicates)
    labels = np.unique(reference)
    for label in labels:
        values = delta[reference == label]
        differences, counts = np.unique(values, return_counts=True)
        draws = rng.multinomial(len(values), counts / len(values), size=replicates)
        estimates += (draws @ differences) / (len(values) * len(labels))
    return np.quantile(estimates, [0.025, 0.975])


def plotted_intervals(test, replicates=20000):
    """Reuse each protein bootstrap draw across all three tasks for the plotted cohort."""
    rng = np.random.default_rng(20261030)
    estimates = {task: np.empty(replicates) for task in CLASSES}
    masks = {}
    for task, (positive, _) in CLASSES.items():
        pos = test[task].eq(positive).to_numpy()
        correct = test[task].eq(test[f"pred_{task}"]).to_numpy()
        masks[task] = (pos, pos & correct, ~pos & correct)
    for start in range(0, replicates, 250):
        stop = min(start + 250, replicates)
        rows = rng.integers(len(test), size=(stop - start, len(test)))
        for task, (pos, correct_pos, correct_neg) in masks.items():
            npos = pos[rows].sum(axis=1)
            with np.errstate(divide="ignore", invalid="ignore"):
                estimates[task][start:stop] = (correct_pos[rows].sum(axis=1) / npos
                                                + correct_neg[rows].sum(axis=1) / (len(test) - npos)) / 2
    return {task: np.nanquantile(draws, [0.025, 0.975]) for task, draws in estimates.items()}


def structural_baselines(train, test, groups):
    rows = []
    for task in CLASSES:
        predictions = {}
        for features in (["alpha_frac", "beta_frac"], ["alpha_frac", "beta_frac", "length"]):
            for weighting in ("balanced", None):
                tree = DecisionTreeClassifier(max_depth=3, min_samples_leaf=40,
                                              class_weight=weighting, random_state=2456)
                tree.fit(train[features], train[task])
                feature_names = "fractions_length" if "length" in features else "fractions"
                name = f"tree_{feature_names}_{weighting or 'natural'}"
                predictions[name] = tree.predict(test[features])
        for group, mask in groups.items():
            reference = test.loc[mask, task]
            model = test.loc[mask, f"pred_{task}"]
            vlm = metrics(reference, model, task)
            rows.append(dict(group=group, task=task, classifier="Cephalo", **vlm))
            for name, all_predictions in predictions.items():
                pred = all_predictions[mask]
                scores = metrics(reference, pred, task)
                lo, hi = bootstrap_difference(reference, model, pred)
                rows.append(dict(group=group, task=task, classifier=name, **scores,
                                 vlm_minus_tree_ba=vlm["balanced_accuracy"] - scores["balanced_accuracy"],
                                 difference_ci_low=lo, difference_ci_high=hi))
    return pd.DataFrame(rows)


def general_class_counts(test, groups):
    rows = []
    for group, mask in groups.items():
        subset = test.loc[mask]
        for task in QUESTIONS:
            for label, members in subset.groupby(task):
                correct = members[f"pred_{task}"].eq(label).sum()
                rows.append(dict(group=group, task=task, reference_label=label, support=len(members),
                                 correct=int(correct), recall=correct / len(members)))
    return pd.DataFrame(rows)


def shared_silk_scores(direct, staged):
    shared = direct.index.intersection(staged.index).sort_values()
    rows = []
    for task in QUESTIONS:
        gold = direct.loc[shared, task]
        if not gold.equals(staged.loc[shared, task]):
            raise ValueError(f"Reference labels differ between spider-silk profiles for {task}")
        d = direct.loc[shared, f"pred_{task}"].eq(gold)
        s = staged.loc[shared, f"pred_{task}"].eq(gold)
        rows.append(dict(task=task, questions=len(shared), direct_correct=int(d.sum()),
                         staged_correct=int(s.sum()), both_correct=int((d & s).sum()),
                         direct_only_correct=int((d & ~s).sum()), staged_only_correct=int((~d & s).sum()),
                         both_wrong=int((~d & ~s).sum())))
    scores = pd.DataFrame(rows).set_index("task")
    scores.loc["all"] = scores.sum()
    scores.insert(0, "proteins", len(shared))
    return scores.reset_index()


def matched_pairs(test, task):
    """Maximize the number of disjoint opposite-label pairs, then minimize their distances."""
    pos_label, neg_label = CLASSES[task]
    pos = test.loc[test[task] == pos_label]
    neg = test.loc[test[task] == neg_label]

    def differences(field):
        return np.abs(pos[field].to_numpy(dtype=float)[:, None] - neg[field].to_numpy(dtype=float))

    da = differences("alpha_frac")
    db = differences("beta_frac")
    dl = differences("length") / np.maximum(pos.length.to_numpy()[:, None], neg.length.to_numpy())
    same_structure = pos.structure.to_numpy()[:, None] == neg.structure.to_numpy()
    allowed = same_structure & (da <= 0.05) & (db <= 0.05) & (dl <= 0.10)
    distances = da / 0.05 + db / 0.05 + dl / 0.10
    penalty = 4 * (len(test) + 1)
    row, col = linear_sum_assignment(np.where(allowed, distances, penalty))
    valid = allowed[row, col]
    row, col = row[valid], col[valid]
    return pd.DataFrame({
        "task": task, "positive_id": pos.index.to_numpy()[row], "negative_id": neg.index.to_numpy()[col],
        "predominant_structure": pos.structure.to_numpy()[row],
        "alpha_fraction_difference": da[row, col], "beta_fraction_difference": db[row, col],
        "relative_length_difference": dl[row, col],
    })


def evaluate_pairs(test, pairs, task):
    pos_label, neg_label = CLASSES[task]
    pred = test[f"pred_{task}"]
    pos = pred.loc[pairs.positive_id].to_numpy()
    neg = pred.loc[pairs.negative_id].to_numpy()
    if not set(np.concatenate([pos, neg])) <= {pos_label, neg_label}:
        raise ValueError("Matched-pair direction test requires two resolved predicted labels")
    both = int(((pos == pos_label) & (neg == neg_label)).sum())
    reversed_pairs = int(((pos == neg_label) & (neg == pos_label)).sum())
    ties = len(pairs) - both - reversed_pairs
    p = binomtest(both, both + reversed_pairs, 0.5, alternative="greater").pvalue if both + reversed_pairs else 1.0
    return dict(task=task, pairs=len(pairs), both_correct=both, both_reversed=reversed_pairs,
                same_label=ties, balanced_accuracy=(2 * both + ties) / (2 * len(pairs)),
                one_sided_sign_p=p)


def run(benchmark, cache, out, threads):
    cache.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    datasets = {domain: read_dataset(domain, cache) for domain in DATASETS}
    tests = {profile: read_test(benchmark, profile, datasets[domain])
             for profile, domain in PROFILES.items()}
    general_train = datasets["general"].drop(tests["general_only"].index)
    pairs = []
    pair_results = []
    similarity = []
    subgroup_scores = []
    inventory = []
    for name, frame in {**datasets, **tests}.items():
        lengths = frame.sequence.str.len()
        if not lengths.eq(frame.length).all():
            raise ValueError(f"Recorded and actual sequence lengths disagree in {name}")
        inventory.append(dict(partition=name, proteins=len(frame), eight_named_views=int(frame.has_eight_views.sum()),
                              minimum_length=int(lengths.min()), maximum_length=int(lengths.max()),
                              longer_than_128=int((lengths > 128).sum())))
    for profile, domain in PROFILES.items():
        test = tests[profile]
        train_sequences = datasets[domain].drop(test.index).sequence
        if profile == "spider_staged":
            train_sequences = pd.concat([train_sequences, general_train.sequence])
        neighbors = training_similarity(test, train_sequences, cache, threads)
        neighbors["profile"] = profile
        similarity.append(neighbors.reset_index())
        high = neighbors.max_detected_identity.ge(0.90)
        moderate = neighbors.max_detected_identity.ge(0.30)
        groups = {"all": np.ones(len(test), dtype=bool), "at_least_90": high, "no_hit_at_90": ~high,
                  "no_hit_at_30": ~moderate}
        if profile == "general_only":
            baseline = structural_baselines(general_train, test, groups)
            whole = baseline.loc[baseline.group == "all"].drop(columns="group")
            whole.to_csv(out / "structural-baselines.csv", index=False)
            baseline.loc[baseline.group != "all"].to_csv(out / "baseline-by-similarity.csv", index=False)
            general_class_counts(test, groups).to_csv(out / "general-task-class-counts.csv", index=False)
            hydrophobic = test.assign(
                training_match=np.where(high, "at_least_90", "no_hit_at_90"),
                correct=test.pred_hydrophobicity.eq(test.hydrophobicity),
            )
            hydrophobic_counts = (
                hydrophobic.groupby(["training_match", "structure", "hydrophobicity"]).correct
                .agg(support="size", correct="sum").reset_index()
            )
            hydrophobic_counts.to_csv(out / "hydrophobicity-by-structure-and-similarity.csv", index=False)
        for group, mask in groups.items():
            subset = test.loc[mask]
            intervals = plotted_intervals(subset) if profile == "general_only" and group in ("at_least_90", "no_hit_at_90") else {}
            for task in CLASSES:
                scores = metrics(subset[task], subset[f"pred_{task}"], task)
                if task in intervals:
                    scores["ba_ci_low"], scores["ba_ci_high"] = intervals[task]
                subgroup_scores.append(dict(profile=profile, group=group, task=task, proteins=len(subset), **scores))
    for task in CLASSES:
        matched = matched_pairs(tests["general_only"], task)
        pairs.append(matched)
        pair_results.append(evaluate_pairs(tests["general_only"], matched, task))
    summary = pd.DataFrame(pair_results)
    order = summary.one_sided_sign_p.sort_values().index
    holm = summary.loc[order, "one_sided_sign_p"].to_numpy() * np.arange(len(summary), 0, -1)
    summary.loc[order, "holm_p"] = np.minimum(1.0, np.maximum.accumulate(holm))
    for name, table in {
        "matched-pairs": pd.concat(pairs), "matched-pair-scores": summary,
        "shared-silk-scores": shared_silk_scores(tests["spider_only"], tests["spider_staged"]),
        "training-sequence-matches": pd.concat(similarity), "similarity-subgroup-scores": pd.DataFrame(subgroup_scores),
        "dataset-inventory": pd.DataFrame(inventory),
    }.items():
        table.to_csv(out / f"{name}.csv", index=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--benchmark", type=Path, required=True, help=f"Benchmark checkout at {BENCHMARK_COMMIT}")
    parser.add_argument("--cache", type=Path, required=True, help="Scratch directory for projected dataset metadata and MMseqs2")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()
    run(args.benchmark, args.cache, args.out, args.threads)
