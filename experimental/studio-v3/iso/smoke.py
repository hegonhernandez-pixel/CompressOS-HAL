"""Exercise the shipped launcher, authenticated HTTP API, media decoder and render CLI."""
import json
import os
import time
from pathlib import Path
import subprocess
import sys
import tempfile
import urllib.request

app, media = (Path(p).resolve() for p in sys.argv[1:])
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    server = subprocess.Popen([str(app/'compressos-studio'), 'interfaz', '--port', '0',
                               '--data', str(work/'state')], stdout=subprocess.PIPE, text=True, env=dict(os.environ, STUDIO_MEDIA=str(media)))
    try:
        url, token = server.stdout.readline().strip().split()[-1].split('#')
        def request(path, data=None):
            req = urllib.request.Request(url+path, data, {'Authorization': 'Bearer '+token})
            with urllib.request.urlopen(req, timeout=20) as response:
                return response.read()
        assert b'studio.js' in request('')
        project = json.loads(request('api/projects', b'{}'))
        picture = next(media.glob('*.jpg'))
        audio = next(media.glob('*.mp3'))
        route = 'api/projects/' + project['id']
        def post(path, obj):
            return json.loads(request(path, json.dumps(obj).encode()))
        catalog = json.loads(request('api/bundled'))
        assert picture.name in catalog and audio.name in catalog
        uploaded = json.loads(request(route+'/media/jpg', picture.read_bytes()))
        visual = post(route+'/bundled', {'name': picture.name})
        assert uploaded == visual
        track = post(route+'/bundled', {'name': audio.name})
        project['scenes'] = [dict(id='pilot', duration_ms=500,
                                  visual=dict(kind='image', files=[visual['name']]), audio=track['name'])]
        post(route, project)
        post('api/profile', dict(width=160, height=90, fps=6, codec='vp9'))
        job = post(route+'/render', {})
        post('api/jobs/run', {})
        for attempt in range(120):
            state = next(x for x in json.loads(request('api/jobs')) if x['id'] == job['id'])
            if state['status'] == 'done':
                break
            if state['status'] == 'failed':
                raise RuntimeError(state['error'])
            time.sleep(1)
        else:
            raise RuntimeError('Render queue timed out')
        result = work/'download.webm'
        result.write_bytes(request(route+'/file/'+job['file']))
        streams = json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(result)]))
        assert {s['codec_name'] for s in streams['streams']} == {'vp9','opus'}
    finally:
        server.terminate()
        server.wait()
