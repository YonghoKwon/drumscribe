"""ADT_STR reduced pitches are NOT General MIDI pitches. Never interchange them."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Instrument:
    name: str
    label: str
    step: str
    octave: int
    head: str
    gm: int


INSTRUMENTS = {
    'kick': Instrument('kick', 'Kick', 'F', 4, 'normal', 36),
    'snare': Instrument('snare', 'Snare', 'C', 5, 'normal', 38),
    'side_stick': Instrument('side_stick', 'Side stick', 'C', 5, 'x', 37),
    'closed_hat': Instrument('closed_hat', 'Closed HH', 'G', 5, 'x', 42),
    'open_hat': Instrument('open_hat', 'Open HH (o)', 'G', 5, 'circle-x', 46),
    'pedal_hat': Instrument('pedal_hat', 'Pedal HH', 'D', 4, 'x', 44),
    'high_tom': Instrument('high_tom', 'High tom', 'E', 5, 'normal', 50),
    'mid_tom': Instrument('mid_tom', 'Mid tom', 'D', 5, 'normal', 48),
    'floor_tom': Instrument('floor_tom', 'Floor tom', 'A', 4, 'normal', 41),
    'crash': Instrument('crash', 'Crash', 'A', 5, 'x', 49),
    'ride': Instrument('ride', 'Ride', 'F', 5, 'x', 51),
    'ride_bell': Instrument('ride_bell', 'Ride bell (unsupported)', 'F', 5, 'diamond', 53),
    'china': Instrument('china', 'China', 'B', 5, 'x', 52),
    'splash': Instrument('splash', 'Splash', 'C', 6, 'x', 55),
}

# All 26 reduced outputs from the pinned upstream MappingUtils.
ADT_PITCH = {
    35: 'kick', 36: 'kick', 37: 'side_stick', 38: 'snare',
    39: 'hand_clap', 40: 'snare', 41: 'floor_tom', 42: 'closed_hat',
    43: 'pedal_hat', 44: 'open_hat', 45: 'mid_tom', 46: 'crash',
    47: 'high_tom', 48: 'ride', 49: 'china', 50: 'tambourine',
    51: 'splash', 52: 'cowbell', 53: 'vibraslap', 54: 'congas_timbales',
    55: 'shaker', 56: 'whistle', 57: 'guiro', 58: 'claves',
    59: 'cuica', 60: 'triangle',
}
GM_PITCH = {
    35: 'kick', 36: 'kick', 37: 'side_stick', 38: 'snare', 39: 'hand_clap',
    40: 'snare', 41: 'floor_tom', 43: 'floor_tom', 45: 'floor_tom',
    42: 'closed_hat', 44: 'pedal_hat', 46: 'open_hat',
    47: 'mid_tom', 48: 'mid_tom', 50: 'high_tom',
    49: 'crash', 57: 'crash', 51: 'ride', 59: 'ride',
    53: 'ride_bell', 52: 'china', 55: 'splash',
}
# E-GMD replays the original GMD Roland notes, not General MIDI notes.
EGMD_PITCH = {
    36: 'kick', 37: 'side_stick', 38: 'snare', 40: 'snare',
    48: 'high_tom', 50: 'high_tom', 45: 'mid_tom', 47: 'mid_tom',
    43: 'floor_tom', 58: 'floor_tom',
    22: 'closed_hat', 42: 'closed_hat', 26: 'open_hat', 46: 'open_hat',
    44: 'pedal_hat', 49: 'crash', 55: 'crash', 57: 'crash', 52: 'crash',
    51: 'ride', 59: 'ride', 53: 'ride_bell',
}
BASIC = {**{x: 'hat' for x in ('closed_hat', 'open_hat', 'pedal_hat')},
         'kick': 'kick', 'snare': 'snare', 'side_stick': 'snare'}
DETAIL = {**{x: x for x in INSTRUMENTS}, 'ride_bell': 'ride'}
G7 = ('crash', 'ride', 'open_hat', 'closed_hat', 'tom')


def group(name, detail=False):
    if not detail:
        return BASIC.get(name)
    if name in ('high_tom', 'mid_tom', 'floor_tom'):
        return 'tom'
    return DETAIL.get(name)
