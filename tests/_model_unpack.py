"""The converter's look into a model the editor has downloaded (F5 Models, 0.42.6; called by tests/garment_studio.py).

The editor puts two files into a job folder, listing.json (the site's own answer about the model) and model.part (the file as it
came), and starts "modmee_garment.exe unpack". Both are untrusted. Out comes a checked GLB in the library with its credit, or a
refusal in our own words and nothing at all.
"""
import hashlib
import json
import struct

ID = '0123456789abcdef0123456789abcdef'


def listing(**change):
    card = dict(uid=ID, name='Blue shirt', user=dict(username='demo'), license=dict(uid='322a749bcfa841b29dff1e8a1bb74b0b', label='CC Attribution'),
                thumbnails=dict(images=[dict(width=320, url='https://media.sketchfab.com/test.png')]), isDownloadable=True, isAgeRestricted=False)
    return json.dumps(dict(card, **change))


# Card::fingerprint() of that listing: what the player saw on the page when they pressed the button
CHECK = hashlib.sha256(('Blue shirt by demo / CC Attribution / https://sketchfab.com/models/' + ID +
                        '\nhttps://creativecommons.org/licenses/by/4.0/; Credit the creator, Sketchfab and any changes\n').encode()).hexdigest()


def exercise(run, answer, helper, base):
    from model_delivery import original, scene_files, make_zip
    glb = original()
    archive = make_zip(scene_files(glb)[0])
    plugins = base/'plugins'
    plugins.mkdir(parents=True)
    kept = plugins/'modmee_garments/sketchfab'

    def unpack(name, model, about=None, gltf='0', check=CHECK, model_id=ID, expect=0):
        job = base/'jobs'/name
        job.mkdir(parents=True)
        if about is not False:
            (job/'listing.json').write_text(listing() if about is None else about)
        if model is not None:
            (job/'model.part').write_bytes(model)
        before = {p: p.read_bytes() for p in job.iterdir()}
        r = run(helper, 'unpack', '--job', job, '--plugins', plugins, '--id', model_id, '--check', check, '--gltf', gltf, expect=expect)
        after = {p: p.read_bytes() for p in job.iterdir()}
        log = after.pop(job/'conv.log')  # (its own log, as in every job folder)
        assert after == before and ID.encode() not in log and b'https' not in log, (name, log[-300:])  # it only reads there; the editor takes the folder away
        return r

    r = unpack('glb', glb)
    page = [l.split('\t') for l in r.stdout.splitlines() if l.startswith('M ')]
    assert [p[0] for p in page] == ['M page', 'M card'] and page[0][2] == hashlib.sha256(glb).hexdigest() and page[1][1] == ID, r.stdout
    assert answer(r, 'OK') == 'unpack' and 'PROGRESS 90 Checking the model' in r.stdout, r.stdout
    model = kept/page[0][2]/'model.glb'
    assert model.read_bytes() == glb and 'demo' in (model.parent/'CREDIT.txt').read_text() and 'CC Attribution' in (model.parent/'CREDIT.txt').read_text()

    r = unpack('gltf', archive, gltf='1')
    sha = [l.split('\t')[2] for l in r.stdout.splitlines() if l.startswith('M page')][0]
    packed = (kept/sha/'model.glb').read_bytes()
    assert packed[:4] == b'glTF' and hashlib.sha256(packed).hexdigest() == sha and 'PROGRESS 85 Packing the glTF files into one GLB' in r.stdout

    library = sorted(str(p.relative_to(kept)) for p in kept.rglob('*'))
    big = b'glTF' + struct.pack('<II', 2, 97 << 20) + bytes((97 << 20) - 12)
    for name, model, options, words in (
            ('half', glb[:len(glb)//2], {}, 'Invalid GLB chunks.'), ('nothing', b'', {}, 'self-contained binary GLB'), ('zeros', bytes(5000), {}, 'self-contained binary GLB'),
            ('web page', b'<html>expired</html>' * 20, {}, 'self-contained binary GLB'), ('archive as GLB', archive, {}, 'self-contained binary GLB'),
            ('GLB as archive', glb, dict(gltf='1'), 'The glTF archive is damaged.'), ('half an archive', archive[:len(archive)//2], dict(gltf='1'), 'The glTF archive is damaged.'),
            ('too big', big, {}, None), ('no file', None, {}, None), ('no listing', glb, dict(about=False), None),
            ('half a listing', glb, dict(about=listing()[:200]), "JSON is not valid"), ('zeros as listing', glb, dict(about='\0' * 500), "JSON is not valid"),
            ('deep listing', glb, dict(about='[' * 100000), 'nested too deeply'), ('endless listing', glb, dict(about=' ' * (3 << 20)), None),
            ('another title', glb, dict(about=listing(name='Red shirt')), 'Listing changed. Search again to review.'),
            ('another model', glb, dict(about=listing(uid='f' * 32)), 'Listing changed. Search again to review.'),
            ('another id', glb, dict(model_id='f' * 32), 'Listing changed. Search again to review.'),
            ('another check', glb, dict(check='0' * 64), 'Listing changed. Search again to review.'), ('no check', glb, dict(check=''), 'Listing changed. Search again to review.'),
            ('restricted', glb, dict(about=listing(isAgeRestricted=True)), None), ('not for download', glb, dict(about=listing(isDownloadable=False)), None)):
        r = unpack(name, model, expect=1, **options)
        said = answer(r, 'FAIL')
        assert said and (words is None or words in said), (name, r.stdout[-600:])
        assert not [l for l in r.stdout.splitlines() if l.startswith('M ')] and 'AddressSanitizer' not in r.stdout, (name, r.stdout[-600:])
        assert '<html>' not in r.stdout and str(base) not in said, (name, said)
        assert sorted(str(p.relative_to(kept)) for p in kept.rglob('*')) == library, name
    print('PASS the converter checks and packs a downloaded model: GLB and glTF archive kept with their credit; 21 broken, swapped or changed ones leave nothing')
