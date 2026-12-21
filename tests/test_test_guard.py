import pytest

from policy import load_policy
from test_guard import analyze, analyze_diff, analyze_texts, language_of, split_diff

POLICY = load_policy()

PY = """\
def test_total():
    assert total([1, 2]) == 3


def test_empty():
    assert total([]) == 0
"""


# --- language detection -------------------------------------------------------
@pytest.mark.parametrize(
    "path,lang",
    [
        ("tests/test_x.py", "python"),
        ("pkg/thing_test.py", "python"),
        ("tests/helpers.py", "python"),  # inside a test dir
        ("app/core/x.py", None),
        ("src/a.test.ts", "javascript"),
        ("src/a.spec.jsx", "javascript"),
        ("src/a.ts", None),
        ("pkg/a_test.go", "go"),
        ("pkg/a.go", None),
        ("src/test/java/FooTest.java", "java"),
        ("app/FooTest.kt", "java"),
        ("README.md", None),
    ],
)
def test_language_of(path, lang):
    assert language_of(path, POLICY) == lang


def test_language_of_respects_enabled_languages():
    policy = {**POLICY, "tests": {**POLICY["tests"], "languages": ["go"]}}
    assert language_of("tests/test_x.py", policy) is None


# --- python ---------------------------------------------------------------------
def test_python_unchanged_and_added_tests_pass():
    assert analyze_texts(PY, PY, "python") == []
    assert (
        analyze_texts(PY, PY + "\n\ndef test_neg():\n    assert total([-1]) == -1\n", "python")
        == []
    )


@pytest.mark.parametrize(
    "marker",
    ["@pytest.mark.skip", '@pytest.mark.skip(reason="x")', "@pytest.mark.xfail", "@unittest.skip"],
)
def test_python_skip_markers_flagged(marker):
    new = PY.replace("def test_empty", f"{marker}\ndef test_empty")
    assert any("skip" in f for f in analyze_texts(PY, new, "python"))


def test_python_missing_sample_skipif_allowed_other_flagged():
    ok = ["@pytest.mark.skipif(", "    not SAMPLE.exists(), reason='absent'", ")"]
    assert analyze(ok, [], "python", (".exists()",)) == []
    bad = ["@pytest.mark.skipif(sys.platform == 'linux', reason='broken')"]
    assert any("conditional" in f for f in analyze(bad, [], "python", (".exists()",)))


def test_python_removed_and_weakened():
    assert analyze_texts(PY, PY.split("\n\n\n")[0] + "\n", "python") == [
        "1 test(s) removed",
        "1 assertion(s) removed",
    ]
    assert analyze_texts(
        PY, PY.replace("    assert total([]) == 0", "    total([])"), "python"
    ) == ["1 assertion(s) removed"]


def test_markers_in_strings_and_comments_ignored():
    added = [
        '    ["@pytest.mark.skip", "@pytest.mark.xfail"],',
        "    # @pytest.mark.skip",
        "    x = 'it.skip(\"a\")'",
    ]
    assert analyze(added, [], "python") == []
    assert analyze(added[2:], [], "javascript") == []


# --- javascript -----------------------------------------------------------------
JS = """\
describe('total', () => {
  it('adds', () => {
    expect(total([1, 2])).toBe(3);
  });
  test('empty', () => {
    expect(total([])).toBe(0);
  });
});
"""


@pytest.mark.parametrize(
    "old,new",
    [
        ("  it('adds'", "  it.skip('adds'"),
        ("  it('adds'", "  xit('adds'"),
        ("  test('empty'", "  test.only('empty'"),
        ("describe('total'", "describe.skip('total'"),
    ],
)
def test_js_skip_and_focus_flagged(old, new):
    assert any(
        "skip/xfail/focus" in f for f in analyze_texts(JS, JS.replace(old, new), "javascript")
    )


def test_js_removed_expectation_flagged_and_new_test_ok():
    weakened = JS.replace("    expect(total([])).toBe(0);\n", "")
    assert analyze_texts(JS, weakened, "javascript") == ["1 assertion(s) removed"]
    more = JS.replace("});\n", "  it.each([[1]])('n %i', (n) => { expect(n).toBe(1); });\n});\n", 1)
    assert analyze_texts(JS, JS + "", "javascript") == []
    assert analyze_texts(JS, more, "javascript") == []


# --- go -------------------------------------------------------------------------
GO = """\
func TestTotal(t *testing.T) {
	if total(1, 2) != 3 {
		t.Errorf("bad")
	}
}
"""


def test_go_skip_rules():
    unconditional = GO.replace("\tif total", '\tt.Skip("later")\n\tif total')
    assert any("conditional skip" in f for f in analyze_texts(GO, unconditional, "go"))
    short_mode = GO.replace(
        "\tif total", '\tif testing.Short() {\n\t\tt.Skip("short")\n\t}\n\tif total'
    )
    assert analyze_texts(GO, short_mode, "go", ("testing.Short()",)) == []


def test_go_removed_test_flagged():
    assert analyze_texts(GO, "", "go") == ["1 test(s) removed", "1 assertion(s) removed"]


# --- java -----------------------------------------------------------------------
JAVA = """\
    @Test
    void adds() {
        assertEquals(3, total(1, 2));
    }
"""


def test_java_disabled_flagged():
    new = JAVA.replace("    @Test", "    @Disabled\n    @Test")
    assert any("skip/xfail/focus" in f for f in analyze_texts(JAVA, new, "java"))


# --- unified diffs ----------------------------------------------------------------
DIFF = """\
diff --git a/tests/test_a.py b/tests/test_a.py
--- a/tests/test_a.py
+++ b/tests/test_a.py
@@ -1,2 +1,2 @@
-    assert a == 1
+    a == 1
diff --git a/src/b.test.ts b/src/b.test.ts
--- a/src/b.test.ts
+++ b/src/b.test.ts
@@ -1 +1 @@
-  it('x', () => {
+  it.skip('x', () => {
diff --git a/app/main.py b/app/main.py
--- a/app/main.py
+++ b/app/main.py
@@ -1 +1 @@
-    assert config
+    pass
diff --git a/tests/test_gone.py b/tests/test_gone.py
deleted file mode 100644
--- a/tests/test_gone.py
+++ /dev/null
@@ -1,2 +0,0 @@
-def test_gone():
-    assert True
"""


def test_split_diff_tracks_files_including_deletions():
    files = split_diff(DIFF)
    assert set(files) == {"tests/test_a.py", "src/b.test.ts", "app/main.py", "tests/test_gone.py"}
    assert files["tests/test_gone.py"] == ([], ["def test_gone():", "    assert True"])


def test_analyze_diff_groups_by_language_and_ignores_production_code():
    findings = analyze_diff(DIFF, POLICY)
    assert "[python] 1 test(s) removed" in findings
    assert "[python] 2 assertion(s) removed" in findings
    assert any(f.startswith("[javascript] new skip") for f in findings)
    assert "[javascript] 1 test(s) removed" in findings  # a skipped test no longer runs
    assert len(findings) == 4  # app/main.py is not a test file


def test_b_hub_own_files_are_never_tests_and_cannot_mask_a_removal():
    # Regression: the vendored .b-hub/scripts/test_guard.py matched test_*.py and its
    # source's "assert" words hid a removed assertion elsewhere in the same commit.
    assert language_of(".b-hub/scripts/test_guard.py", POLICY) is None
    diff = (
        "--- /dev/null\n+++ b/.b-hub/scripts/test_guard.py\n@@ -0,0 +1 @@\n"
        "+ASSERTION = re.compile(r'\\bassert\\b')\n"
        "--- a/tests/test_x.py\n+++ b/tests/test_x.py\n@@ -1 +1 @@\n"
        "-    assert a == 1\n+    # assert a == 1\n"
    )
    assert analyze_diff(diff, POLICY) == ["[python] 1 assertion(s) removed"]
