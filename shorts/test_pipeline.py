import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np

import analytics
import audio_fx
import metadata


class PipelineTests(unittest.TestCase):
    def test_dialogue_routing(self):
        segs = audio_fx.parse_dialogue_segments(
            'The Tollman growls, "Pay the debt."', 'lessac', 'ryan'
        )
        self.assertEqual(segs, [('The Tollman growls', 'lessac'), ('Pay the debt.', 'ryan')])

    def test_procedural_sfx_headroom_and_finite(self):
        for fn in (
            audio_fx.sfx_whoosh,
            audio_fx.sfx_impact,
            audio_fx.sfx_metallic_clang,
            audio_fx.sfx_glass_shatter,
            audio_fx.sfx_lantern_swarm,
            audio_fx.sfx_stone_lock,
            audio_fx.sfx_brass_clink,
        ):
            sig = fn()
            self.assertGreater(len(sig), 100)
            self.assertTrue(np.all(np.isfinite(sig)))
            self.assertLessEqual(float(np.max(np.abs(sig))), 1.25)

    def test_word_timings_monotonic(self):
        sig = np.sin(np.linspace(0, 800, 44100)).astype(np.float32) * 0.2
        words = audio_fx.compute_word_timings(
            'In this town, every broken promise steals a lantern.', 0.14, 3.2, sig, 44100
        )
        self.assertEqual(len(words), 9)
        self.assertGreaterEqual(words[0]['start'], 0.14)
        self.assertLessEqual(words[-1]['end'], 3.35)
        for a, b in zip(words, words[1:]):
            self.assertLessEqual(a['start'], a['end'])
            self.assertLessEqual(a['end'], b['end'])

    def test_metadata_generation(self):
        ep = json.loads(Path('queue/lantern-debt-1.json').read_text())
        ep.update(lines=[s for _, s in ep['shots']] + [''], out_w=1080, out_h=1920)
        with tempfile.TemporaryDirectory() as tmp, patch.object(metadata, 'OUT', Path(tmp)):
            meta = metadata.build_metadata(ep, '2026-12-30T19:00:00+05:30')
            self.assertIn('#Shorts', meta['title'])
            self.assertIn('iw-lantern-debt-1', meta['tags'])
            self.assertTrue(any(t.startswith('script-') for t in meta['tags']))
            self.assertEqual(meta['resolution'], '1080x1920')
            self.assertEqual(meta['part'], 1)
            self.assertTrue((Path(tmp) / 'metadata.json').is_file())

    def test_adaptive_strategy_rules(self):
        # Incomplete data -> standalone
        self.assertEqual(analytics.decide_series_plan({'engaged_views': 100, 'average_view_percentage': 80}, [])['decision'], 'standalone')
        base = [{'engaged_views': 1000, 'average_view_percentage': 70.0} for _ in range(5)]
        # Low -> retire after part 1
        self.assertEqual(analytics.decide_series_plan({'engaged_views': 600, 'average_view_percentage': 50.0}, base)['decision'], 'retire_after_part_1')
        # Average -> 2-3 parts
        self.assertEqual(analytics.decide_series_plan({'engaged_views': 1100, 'average_view_percentage': 72.0}, base)['decision'], 'continue_2_to_3_parts')
        # High -> 4-5 parts
        self.assertEqual(analytics.decide_series_plan({'engaged_views': 1600, 'average_view_percentage': 75.0}, base)['decision'], 'extend_4_to_5_parts')


if __name__ == '__main__':
    unittest.main()
