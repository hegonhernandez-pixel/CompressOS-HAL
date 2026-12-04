"""Exercise the shipped launcher, authenticated HTTP API, media decoder and render CLI."""
import json
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import urllib.request

app, media = (Path(p).resolve() for p in sys.argv[1:])
with tempfile.TemporaryDirectory() as directory:
    work = Path(directory)
    server = subprocess.Popen([str(app/'compressos-studio'), 'interfaz', '--port', '0',
                               '--data', str(work/'state')], stdout=subprocess.PIPE, text=True)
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
        for resource in (picture, audio):
            route = 'api/projects/{}/media/{}'.format(project['id'], resource.suffix[1:])
            assert json.loads(request(route, resource.read_bytes()))['name'].startswith('media/')
        for resource in (picture, audio):
            shutil.copyfile(resource, work/resource.name)
        scene = dict(id='pilot', duration_ms=500, visual=dict(kind='image', files=[picture.name]), audio=audio.name)
        (work/'project.json').write_text(json.dumps(dict(schema_version=1, title='Ventoy', scenes=[scene])))
        subprocess.run([str(app/'compressos-studio'), 'render', str(work/'project.json'), str(work/'out.webm'),
                        '--width','160','--height','90','--fps','6','--codec','vp9'], check=True)
    finally:
        server.terminate()
        server.wait()
