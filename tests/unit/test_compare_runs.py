from scripts.diagnostics.compare_runs import prompt_kind


def test_prompt_kind_tells_order_from_content() -> None:
    a = [{"label": "SOURCE_1", "text": "x"}, {"label": "SOURCE_2", "text": "y"}]
    relabelled = [{"label": "SOURCE_1", "text": "y"}, {"label": "SOURCE_2", "text": "x"}]
    assert prompt_kind(a, list(a)) == "identical"
    assert prompt_kind(a, relabelled) == "reordered"
    assert prompt_kind(a, [a[0], {"label": "SOURCE_2", "text": "z"}]) == "different"
    assert prompt_kind(a, a[:1]) == "different"
