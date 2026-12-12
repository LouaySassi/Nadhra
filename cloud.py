import io
import wave
import requests

def fennec(pcm, key, read_timeout=3):
    buf = io.BytesIO()
    with wave.open(buf,'wb') as out:
        out.setparams((1,2,16000,0,'NONE','NONE'))
        out.writeframes(pcm)
    response = requests.post('https://punica.tn/api/v1/audio/transcriptions',
        headers={'Authorization':'Bearer '+key}, data={'model':'fennec'},
        files={'file':('command.wav',buf.getvalue(),'audio/wav')},
        timeout=(2,read_timeout), allow_redirects=False)
    if not response.ok:
        try:
            body = response.json()
            detail = body.get('error', body.get('detail', body.get('message', 'No details')))
            if isinstance(detail, dict):
                detail = f"{detail.get('code','')} {detail.get('message','')}"
        except (ValueError, AttributeError):
            detail = response.text
        detail = ' '.join(str(detail).replace(key,'[redacted]').split())[:250]
        raise ValueError(f"Punica HTTP {response.status_code}, {len(pcm)/32000:.2f}s audio: {detail}")
    text = response.json()['text']
    if not isinstance(text,str):
        raise ValueError('bad transcript')
    return text
