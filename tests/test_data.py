"""Leakage guard and split checks. The data tests skip if the BES files are not fetched."""
import ast, glob, os
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCORING_ONLY = {"score.py"}           # the only module allowed to read BES codes


def test_builder_modules_never_touch_codes():
    for f in glob.glob(os.path.join(ROOT, "induce", "*.py")):
        if os.path.basename(f) in SCORING_ONLY | {"data.py"}:
            continue
        tree = ast.parse(open(f).read())
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | \
                {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)} | \
                {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
        assert "load_reference" not in names, f"{f} reads BES codes"


HAVE_DATA = os.path.exists(os.path.join(ROOT, "data", "raw", "_data", "proc", "overall_large_coded.rda"))


@pytest.mark.skipif(not HAVE_DATA, reason="BES data not fetched")
def test_builder_loader_has_no_codes_and_splits_are_by_respondent():
    from induce.data import load_builder, assign_splits, SPLIT_TARGETS
    df = load_builder()
    assert list(df.columns) == ["aid", "respondent", "wave", "text"] and df.aid.is_unique
    s = assign_splits(df)
    df = df.assign(split=s.to_numpy())
    assert df.groupby("respondent").split.nunique().max() == 1
    sizes = df.split.value_counts()
    for k, n in SPLIT_TARGETS.items():
        assert n <= sizes[k] < n + 5                          # whole respondents, small overshoot
    assert (assign_splits(df) == s).all()                       # deterministic
