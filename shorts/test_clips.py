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

    def test_popular_creators(self):
        from tempfile import TemporaryDirectory
        api=MagicMock()
        records=[dict(id=str(i),snippet=dict(title='Film',channelId=owner,channelTitle=owner),
                      status=dict(license='creativeCommon',privacyStatus='public'),statistics=dict(viewCount=str(i)))
                 for i,owner in enumerate(['a','b','c','d','e','ours','f'],1)]
        records[-1]['status']['license']='youtube'
        api.search().list.return_value.execute.return_value={'items':[dict(id=dict(videoId=r['id'])) for r in records]}
        api.videos().list.return_value.execute.return_value={'items':records}
        with TemporaryDirectory() as root,patch.object(clips,'ROOT',Path(root)),patch.dict(os.environ,IW_CHANNEL_ID='ours'):
            (Path(root)/'blocked.txt').write_text('e 4')
            with patch('builtins.print'):
                leads=clips.find(api,'animation')
            self.assertEqual([v['views'] for v in leads],[3,2,1])
            self.assertEqual(api.search().list.call_args.kwargs['order'],'viewCount')
            self.assertFalse(clips.eligible(records[4]))

    def test_rights(self):
        api=MagicMock()
        record={'id':'12345678901','snippet':dict(channelId='author',channelTitle='Author',title='Film'),
                'status':dict(privacyStatus='public',license='youtube')}
        api.videos().list.return_value.execute.return_value={'items':[record]}
        with self.assertRaises(ValueError):clips.credit(api,'12345678901')
        record['status']['license']='creativeCommon'
        self.assertIn('Film by Author',clips.credit(api,'12345678901'))
        record['status']['privacyStatus']='private'
        with self.assertRaises(ValueError):clips.credit(api,'12345678901')

    def test_research_cannot_authorize_clipping(self):
        from tempfile import TemporaryDirectory
        api=MagicMock()
        records=[dict(id=str(i)*11,snippet=dict(title='Video',channelId='creator',channelTitle='Author'),
                      status=dict(license=license,privacyStatus=privacy),statistics=dict(viewCount=str(i)))
                 for i,(license,privacy) in enumerate([('creativeCommon','public'),('youtube','public'),('youtube','private')],1)]
        api.search().list.return_value.execute.return_value={'items':[dict(id=dict(videoId=r['id'])) for r in records]}
        response=api.videos().list.return_value.execute
        response.return_value={'items':records}
        with TemporaryDirectory() as root,patch.object(clips,'ROOT',Path(root)),patch('builtins.print'):
            leads=clips.find(api,'shorts',research=True)
            self.assertNotIn('videoLicense',api.search().list.call_args.kwargs)
            self.assertEqual([v['views'] for v in leads],[2,1])
            self.assertIn('permission needed',leads[0]['reuse'])
            self.assertEqual(len(clips.find(api,'shorts')),1)
            response.return_value={'items':[records[1]]}
            with self.assertRaises(ValueError):clips.credit(api,leads[0]['video_id'])

    def test_preferred(self):
        api=MagicMock()
        api.channels().list.return_value.execute.side_effect=[
            dict(items=[dict(id=str(i),snippet=dict(customUrl=h.lower()))])
            for i,h in enumerate(clips.CREATORS)]
        with patch.object(clips,'find',return_value=[1]) as lookup:
            clips.preferred(api)
            self.assertEqual([c.args[2] for c in lookup.call_args_list],['0','1','2','3'])
            self.assertEqual(clips.CREATORS,('@fundamendals-og','@Kaathadiclub','@MrBeast','@IShowSpeed'))

    def test_repost(self):
        api=MagicMock()
        handle=clips.CREATORS[1]
        api.channels().list.return_value.execute.return_value=dict(items=[dict(id='official',snippet=dict(customUrl=handle))])
        api.videos().list.return_value.execute.return_value=dict(items=[dict(id='12345678901',snippet=dict(channelId='copy'),status=dict(license='creativeCommon',privacyStatus='public'))])
        with self.assertRaisesRegex(ValueError,'Wrong original uploader'):
            clips.credit(api,'12345678901',handle)

    def test_disabled(self):
        with patch.dict(os.environ,IW_LIVE='YES',IW_CLIPS_LIVE='NO'),self.assertRaises(ValueError):
            clips.schedule(None,None)

    def test_animation_priority(self):
        for date in ('2027-01-01','2027-01-04','2027-01-06','2027-01-11'):
            self.assertFalse(clips.commentary_slot(yt.parse(date+'T19:00:00+05:30')))
        self.assertTrue(clips.commentary_slot(yt.parse('2027-01-08T13:30:00Z')))
        self.assertFalse(clips.commentary_slot(yt.parse('2027-01-08T23:30:00Z')))

    def test_publish_gates(self):
        title='Scene analysis'
        when=yt.parse('2027-01-08T19:00:00+05:30')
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
