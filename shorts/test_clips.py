import os, unittest
from unittest.mock import MagicMock,patch
import clips
import publisher as yt
from voices import takes
from pathlib import Path

class Pilot(unittest.TestCase):
    def test_role_validation(self):
        with self.assertRaises(ValueError):list(takes(Path('.cache'),['hello'],['unknown']))

    def test_search_filter(self):
        api=MagicMock()
        clips.find(api,'animation')
        self.assertEqual(api.search().list.call_args.kwargs['videoLicense'],'creativeCommon')

    def test_rights(self):
        api=MagicMock()
        record={'snippet':dict(channelTitle='Author',title='Film'),
                'status':dict(privacyStatus='public',license='youtube')}
        api.videos().list.return_value.execute.return_value={'items':[record]}
        with self.assertRaises(ValueError):clips.credit(api,'12345678901')
        record['status']['license']='creativeCommon'
        self.assertIn('Film by Author',clips.credit(api,'12345678901'))
        record['status']['privacyStatus']='private'
        with self.assertRaises(ValueError):clips.credit(api,'12345678901')

    def test_disabled(self):
        with patch.dict(os.environ,IW_LIVE='YES',IW_CLIPS_LIVE='NO'),self.assertRaises(ValueError):
            clips.schedule(None,None)

    def test_publish_gates(self):
        title='Scene analysis'
        when=yt.parse('2026-12-30T19:00:00+05:30')
        review=dict.fromkeys(clips.CHECKS,True)
        review.update(slot=when.isoformat(),files={'source':'good'})
        story=dict(title=title,video_id='12345678901')
        with patch.dict(os.environ,IW_LIVE='YES',IW_CLIPS_LIVE='YES'),patch.object(clips,'read',lambda p: story if p==clips.SPEC else review),patch.object(clips,'receipt',return_value={'source':'good'}),patch.object(clips,'credit',return_value='credit'),patch.object(Path,'read_text',return_value='credit'),patch.object(yt,'recent',return_value=[]) as recent,patch.object(yt,'slot',return_value=when),patch.object(yt,'upload') as upload:
            review['original_analysis']=False
            with self.assertRaises(ValueError):clips.schedule(None,'')
            review['original_analysis']=True
            recent.return_value=[dict(snippet=dict(title=title))]
            with self.assertRaises(ValueError):clips.schedule(None,'')
            recent.return_value=[]
            clips.schedule(None,'')
            upload.assert_called_once()
            self.assertEqual(upload.call_args.args[1]['status']['privacyStatus'],'private')
            review['files']={}
            with self.assertRaises(ValueError):clips.schedule(None,'')
