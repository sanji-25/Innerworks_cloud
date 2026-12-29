import json, os, tempfile, unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch
import publisher as p

now=datetime(2026,12,30,9,tzinfo=p.IST)
wed='2026-12-30T13:30:00Z'
fri='2027-01-01T13:30:00Z'
channel='UC'+'a'*22

def reserved(when):
    return {'status':{'publishAt':when,'privacyStatus':'private'}}

class Test(unittest.TestCase):
    def test_ist(self):
        self.assertEqual(p.slot(now,[]),p.parse(wed))
    def test_occupied(self):
        self.assertEqual(p.slot(now,[reserved(wed)]),p.parse(fri))
    def test_full(self):
        self.assertIsNone(p.slot(now,[reserved(wed),reserved(fri)]))
    def test_late(self):
        self.assertEqual(p.slot(now.replace(hour=18),[]),p.parse(fri))
    def test_wrong_account(self):
        with self.assertRaises(ValueError):
            p.check_channel([{'id':'unknown'}],channel)
    def test_sample(self):
        with self.assertRaisesRegex(ValueError,'Demo'):
            p.check_episode(json.loads(Path('example.json').read_text()),[])
    def test_draft(self):
        ep=json.loads(Path('example.json').read_text())
        ep.update(id='sky-fall',series='Sky')
        ep['shots'][0][1]='In this town nobody can fly.'
        with self.assertRaisesRegex(ValueError,'Duplicate'):
            p.check_episode(ep,[{'snippet':{'title':'Changed','tags':['iw-sky-fall']}}])
    def test_off(self):
        with patch.dict(os.environ,IW_LIVE='NO'),self.assertRaises(ValueError):
            p.publish(None,None)
    def test_verified_upload_and_replay(self):
        api=MagicMock()
        v=api.videos.return_value
        v.insert.return_value.next_chunk.return_value=(None,{'id':'abc'})
        item=reserved(wed)
        item.update(snippet={'channelId':channel})
        item['status']['uploadStatus']='processed'
        v.list.return_value.execute.return_value={'items':[item]}
        ep=json.loads(Path('example.json').read_text())
        ep.update(id='test-episode',series='Sky')
        ep['shots'][1][1]='The city lifted off the earth.'
        target=p.parse(wed).astimezone(p.IST)
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,IW_CHANNEL_ID=channel,IW_LIVE='YES'),patch.object(p,'OUT',Path(tmp)),patch.object(p,'VIDEO',Path('example.json')),patch.object(p,'slot',return_value=target),patch.object(p,'recent',return_value=[]),patch.object(p,'approved',return_value=(ep,{'slot':target.isoformat()})):
            p.publish(api,'list')
            status=v.insert.call_args.kwargs['body']['status']
            self.assertEqual(status['publishAt'],wed)
            self.assertEqual(status['privacyStatus'],'private')
            with self.assertRaises(FileExistsError):p.publish(api,'list')
            v.insert.return_value.next_chunk.assert_called_once()
