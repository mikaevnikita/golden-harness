"""The filled <example> blocks in the agents' prompts pass the parser of their gate.

reviewer and security-auditor: review_check.check_report proves the finding (its quote is at
its line). test-writer: the FAILED lines read as failing tests (tamper_check.read_red_log) and
the gate-red line has the shape tamper_check.red prints.
"""
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import review_check  # noqa: E402
import tamper_check  # noqa: E402

AGENTS = os.path.join(HERE, "..", "..", "agents")
EXAMPLE = re.compile(r"^<example>\n(.*?)^</example>$", re.M | re.S)
RED_LINE = re.compile(r"^- gate-red: (RED (\S+): exit [1-9]\d*, (\d+) failing test\(s\); sealed \d+ "
                      r"test file\(s\) in " + re.escape(tamper_check.SEAL_FILE).replace(
                          re.escape("{change}"), r"[^/]+") + r")$", re.M)


def example(agent):
    with open(os.path.join(AGENTS, agent + ".md"), encoding="utf-8") as f:
        found = EXAMPLE.findall(f.read())
    assert len(found) == 1, f"{agent}.md has {len(found)} <example> blocks, want 1"
    return found[0]


class AgentExampleTests(unittest.TestCase):
    def check(self, agent, report_name):
        source, _, prefix, sevs, blocking, required = next(
            s for s in review_check.SOURCES if s[0] == agent)
        text = example(agent)
        [(fid, f)] = review_check.blocks(text, prefix)
        path, line = f["Location"].rsplit(":", 1)
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, os.path.dirname(path)))
            code = ["# filler"] * (int(line) - 1) + ["    " + f["Quote"].strip("`")]
            with open(os.path.join(root, path), "w", encoding="utf-8") as out:
                out.write("\n".join(code) + "\n")
            report = os.path.join(root, report_name)
            with open(report, "w", encoding="utf-8") as out:
                out.write(text)
            findings, errors = review_check.check_report(
                root, report, source, prefix, sevs, blocking, required, review_check.Git(root, None))
        self.assertEqual(errors, [])
        self.assertEqual(len(findings), 1)
        self.assertTrue(findings[0]["proven"], findings[0]["reason"])
        self.assertTrue(findings[0]["blocking"])
        self.assertIn(findings[0]["confidence"], review_check.CONFIDENCE)

    def test_reviewer_example_is_a_proven_must_fix(self):
        self.check("reviewer", "review-1.md")

    def test_security_auditor_example_is_a_proven_candidate(self):
        self.check("security-auditor", "security-auditor-1.md")

    def test_test_writer_example_matches_gate_red(self):
        text = example("test-writer")
        self.assertRegex(text.splitlines()[0], r"^(DONE|DONE_WITH_CONCERNS|NEEDS_CONTEXT|BLOCKED)\b")
        m = RED_LINE.search(text)
        self.assertIsNotNone(m, "no gate-red line in tamper_check's format")
        failed = "\n".join(line.strip() for line in text.splitlines()
                           if line.strip().startswith("FAILED "))
        failing, recognised, problem = tamper_check.read_red_log(failed)
        self.assertIsNone(problem)
        self.assertEqual(len(failing), int(m.group(3)))
        self.assertTrue(tamper_check.TASK_NAME.match(m.group(2)))


if __name__ == "__main__":
    unittest.main()
