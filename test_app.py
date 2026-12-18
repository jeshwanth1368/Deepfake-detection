"""Run after model setup. No network or external files required."""
import io,unittest,wave
from unittest.mock import patch
import av
from PIL import Image
from app import app
from engine import ROOT

class Workflow(unittest.TestCase):
    def setUp(self):
        self.client=app.test_client()

    def post(self,**data):
        response=self.client.post('/analyze',data=data)
        response.get_data()
        response.close()
        response.request.environ["wsgi.input"].close()
        return response

    def test_bad(self):
        for params in ({},{'claim':'A statement'},{'media':(io.BytesIO(b'bad'),'x.jpg')},
                       {'media':(io.BytesIO(b'bad'),'x.mp4')}):
            self.assertEqual(self.post(**params).status_code,400)

    def test_privacy(self):
        with patch('app.lookup',side_effect=AssertionError('unexpected call')):
            r=self.post(reference='The dog is sleeping.',claim='The dog is sleeping.')
        self.assertGreater(r.json['text']['Supports'],50)
        self.assertEqual(self.client.post('/analyze',headers={'Origin':'https://example.com'}).status_code,403)

    def test_search(self):
        with patch('factcheck.find',return_value=[dict(title='Moon story',excerpt='The moon is round.',
                                                    date='2026-06-02',url='https://factly.in/',publisher='Factly')]):
            r=self.post(online='on',claim='The moon is round.')
        self.assertIn('relation',r.json['web']['sources'][0])
        with patch('factcheck.find',side_effect=OSError()):
            r=self.post(online='on',claim='A moon story')
        self.assertEqual(len(r.json['web']['errors']),2)

    def test_languages(self):
        for tag,claim,ref in [('Telugu','కుక్క నిద్రపోవడం లేదు.','కుక్క నిద్రపోతోంది.'),
                              ('Hindi','कुत्ता नहीं सो रहा है।','कुत्ता सो रहा है।')]:
            r=self.post(reference=ref,claim=claim)
            self.assertEqual(r.json['language'],tag)
            self.assertGreater(r.json['text']['Contradicts'],50)

    def test_image(self):
        with open(ROOT/'static/astronaut.png','rb') as f:
            r=self.post(media=f,heat='on',portrait='on',claim='A dog in the snow.',alternative='An astronaut in an orange suit.')
        self.assertEqual(r.status_code,200)
        row=r.json['samples'][0]
        self.assertGreater(row['cosine'][1],row['cosine'][0])
        self.assertEqual(len(r.json['map']['drops']),16)
        self.assertTrue(0<=r.json['portrait']<=100)

    def test_video(self):
        buf=io.BytesIO()
        im=Image.open(ROOT/'static/astronaut.png').resize((256,256))
        with av.open(buf,'w',format='mp4') as mux:
            st=mux.add_stream('mpeg4',rate=10)
            st.width=st.height=256
            for i in range(20):
                frame=av.VideoFrame.from_image(im)
                for packet in st.encode(frame):mux.mux(packet)
            for packet in st.encode():mux.mux(packet)
        buf.seek(0)
        res=self.post(media=(buf,'test.mp4'))
        self.assertEqual(res.status_code,200,res.json.get('error'))
        self.assertEqual(len(res.json['samples']),10)
        self.assertFalse(res.json['audio']['windows'])

    def test_silence(self):
        buf=io.BytesIO()
        with wave.open(buf,'wb') as f:
            f.setparams((1,2,16000,0,'NONE',''))
            f.writeframes(bytes(64000))
        buf.seek(0)
        r=self.post(media=(buf,'silent.wav'))
        self.assertIsNone(r.json['audio']['windows'][0]['spoof'])

if __name__=='__main__':unittest.main()
