import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import publisher as p
from compare import stats
from freshstack import install

class Direction(unittest.TestCase):
    def test_audio(self):
        self.assertEqual(stats([.5,-.5])['peak_dbfs'],-6.02)
        self.assertEqual(stats([1,0])['clipped_fraction'],.5)
        with self.assertRaises(ValueError): stats([float('nan')])

    def test_untrusted_download(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            install('style-short',b'invalid',Path(tmp))

    def test_review(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(p,'OUT',Path(tmp)),patch.object(p,'VIDEO',Path(tmp)/'episode.mp4'):
            def save(name,data):
                (p.OUT/(name+'.json')).write_text(json.dumps(data))
            save('timings',{'id':'one'})
            save('previous',{'id':'one'})
            p.VIDEO.write_bytes(b'current')
            prior=p.OUT/'previous.mp4'
            prior.write_bytes(b'first')
            receipt=dict(video=p.digest(p.VIDEO),script=p.digest(p.OUT/'timings.json'))
            save('verified',receipt)
            report=dict(receipt,prior_video=p.digest(prior))
            save('direction',report)
            flags='original hook story continuity motion sound captions loop general_audience'.split()
            review=dict(report,**dict.fromkeys(flags,True),source='https://example.org',revision='Changed the opening shot to reveal the clock sooner.')
            save('review',review)
            with self.assertRaisesRegex(ValueError,'listened'):p.approved()
            save('review',dict(review,listened=True))
            self.assertEqual(p.approved()[0]['id'],'one')
            save('previous',{'id':'two'})
            with self.assertRaisesRegex(ValueError,'same episode'):p.approved()
            prior.write_bytes(b'replaced')
            with self.assertRaisesRegex(ValueError,'both renders'):p.approved()
