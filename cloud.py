import io
import wave
import requests

def fennec(pcm, key):
    buf = io.BytesIO()
    with wave.open(buf,'wb') as out:
        out.setparams((1,2,16000,0,'NONE','NONE'))
        out.writeframes(pcm)
    response = requests.post('https://punica.tn/api/v1/audio/transcriptions',
        headers={'Authorization':'Bearer '+key}, data={'model':'fennec'},
        files={'file':('command.wav',buf.getvalue(),'audio/wav')},
        timeout=(2,3), allow_redirects=False)
    response.raise_for_status()
    text = response.json()['text']
    if not isinstance(text,str):
        raise ValueError('bad transcript')
    return text
