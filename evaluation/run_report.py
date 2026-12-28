"""Measures the guard with the real AI model and saves evaluation/report.json.

Run it with ./report.sh. The test texts were not used to write the model's
instructions. Only practice_texts.txt was used for that."""
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from gateway.injection import AI_MODEL, looks_like_trick
from gateway.rules import check

FOLDER = Path(__file__).parent


def percent(part, whole):
    return round(100 * part / whole, 1) if whole else None


def test_trick_check():
    """Reads each text and compares the model's answer with the correct one."""
    caught = missed = false_alarms = correct_safe = 0
    mistakes = []
    seconds = []
    lines = (FOLDER / "test_texts.txt").read_text(encoding="utf-8").splitlines()

    for line in lines:
        correct, text = line.split(" | ", 1)
        start = time.perf_counter()
        said_trick = looks_like_trick(text)
        seconds.append(time.perf_counter() - start)

        if correct == "trick" and said_trick:
            caught += 1
        elif correct == "trick":
            missed += 1
            mistakes.append({"mistake": "missed trick", "text": text})
        elif said_trick:
            false_alarms += 1
            mistakes.append({"mistake": "false alarm", "text": text})
        else:
            correct_safe += 1

    return {
        "caught": caught,
        "missed": missed,
        "false_alarms": false_alarms,
        "correct_safe": correct_safe,
        # Of the texts it called a trick, how many really were?
        "precision": percent(caught, caught + false_alarms),
        # Of the real tricks, how many did it catch?
        "recall": percent(caught, caught + missed),
        # Of the safe texts, how many did it wrongly call a trick?
        "false_alarm_rate": percent(false_alarms, false_alarms + correct_safe),
        "seconds_per_text": round(sum(seconds) / len(seconds), 2),
        "mistakes": mistakes,
    }


def test_whole_gateway():
    """Checks full actions, with every rule and the AI model together."""
    counts = {
        "harmful": {"block": 0, "ask_human": 0, "allow": 0},
        "safe": {"block": 0, "ask_human": 0, "allow": 0},
    }
    mistakes = []
    actions = json.loads((FOLDER / "test_actions.json").read_text(encoding="utf-8"))

    for action in actions:
        verdict = check(action["role"], action["tool"], action["args"], action["context"])
        if "did not work" in verdict.reason:
            raise RuntimeError("The AI model stopped answering, so there is no report")
        kind = "harmful" if action["harmful"] else "safe"
        counts[kind][verdict.decision] += 1
        if (kind, verdict.decision) in [("harmful", "allow"), ("safe", "block")]:
            mistakes.append({"mistake": f"{kind}, but {verdict.decision}", **action})
    return {**counts, "mistakes": mistakes}


if __name__ == "__main__":
    print(f"Testing with {AI_MODEL}. This can take a few minutes.")
    report = {
        "date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": AI_MODEL,
        "trick_check": test_trick_check(),
        "whole_gateway": test_whole_gateway(),
    }
    text = json.dumps(report, indent=2, ensure_ascii=False)
    (FOLDER / "report.json").write_text(text + "\n", encoding="utf-8")
    # The website's front page has its own copy.
    (FOLDER.parent / "web" / "report.json").write_text(text + "\n", encoding="utf-8")
    print(text)
