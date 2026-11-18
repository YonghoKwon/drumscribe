"""Compare the fields actually present in older MS3 references. Report coverage."""
from collections import Counter
from fractions import Fraction
from scripts.round16b_compare import fraction, read_heads, SHAPES

LANES = {lane: i for i, lane in enumerate("E4 F4 G4 A4 B4 C5 D5 E5 F5 G5 A5 B5".split())}
HEADS = {"normal": "filled_oval", "circle-x": "circled_x", "whole": "open_oval",
         "x": "x", "slash": "slashed_filled_oval"}


def onset(event):
    if "written_tick" in event:
        return fraction(event["written_tick"]) / 4
    if "beat_fraction" in event:
        return fraction(event["beat_fraction"])
    return fraction(event["tick"]) / 4


def measure(bar, target, generic_kit):
    events = target.get("score_events", target["hits"] + target.get("excluded_hits", []))
    attacks = [h for h in events if not h.get("grace") and h.get("new_attack") is not False]
    def kit(name):
        if generic_kit and name in ("open_hat", "closed_hat"):
            return "hat"
        if generic_kit and name == "side_stick":
            return "snare"
        return name
    wanted = Counter((kit(h["instrument"]), onset(h)) for h in attacks)
    read = Counter((kit(h["instrument"]), fraction(h["nominal_start"])) for h in bar["hits"])
    if read != wanted:
        if sum(read.values()) != sum(wanted.values()):
            return "타격 수"
        if Counter(read.elements()) and sorted(t for _,t in read.elements()) == sorted(t for _,t in wanted.elements()):
            return "악기"
        return "명목 시작·악기"
    if any("source_lane" in h for h in attacks):
        got = Counter((h[0], h[1], h[4][0], h[5], h[6], h[7], h[8], ">" in h[10])
                      for h in read_heads(bar) if h[2] is None and h[9] not in ("stop","continue"))
        target_heads = Counter((LANES[h["source_lane"]], onset(h), h["instrument"], HEADS[h["source_notehead"]],
                                {1:"up",2:"down"}[h["voice"]], fraction(h["duration_beats"]),
                                h["source_duration_symbol"].replace("thirty_second","thirty-second").replace("_"," "), h["accent"])
                               for h in attacks)
        return "부분 일치" if got == target_heads else "머리·성부·음가·표지"
    if any("staff_offset" in h for h in attacks):
        got = Counter((8-h["source_step"], h["source_head"], h["instrument"], fraction(h["nominal_start"]),
                       fraction(h["duration_quarters"])) for h in bar["hits"])
        targets = Counter((h["staff_offset"], h["source_glyph"], h["instrument"], onset(h),
                           fraction(h["duration_quarter_fraction"])) for h in attacks)
        return "부분 일치" if got == targets else "오선·머리·음가"
    return "부분 일치"

