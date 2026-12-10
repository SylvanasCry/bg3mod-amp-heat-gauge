"""Builds the AMP Heat Gauge mod.

    python -I build.py <out dir> <Divine.exe>

Paths must be absolute (Divine requirement). Requires Pillow and numpy.

Steps: copy src/, draw the icons (art/make_icons.py), write the icon atlas
(DDS with mipmaps), its UV list and TextureBank entry, the tooltip and
controller icon DDS files with their GUI metadata, the localization and
meta.lsx, then pack with Divine.
"""
import io
import os
import shutil
import struct
import subprocess
import sys
from xml.sax.saxutils import escape

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'art'))
import make_icons  # noqa: E402

FOLDER = 'AMPHeatGauge'
MOD_UUID = '49140628-5678-4b8b-8ed1-70741df3e26b'
ATLAS_UUID = '71363e41-bdee-4ce3-af99-481b1ab97f54'
VERSION = (1, 0, 1)  # major, feature, fix; the Version64 build field stays 0
AUTHOR = 'Sylvanas Cry'
NAME = 'AMP Heat Gauge'
DESCRIPTION = 'A portrait indicator for the AMP Void Capsule heat: salvage and dust chances for the rarity you track.'

VARIANT = 'soft_seam'
ICONS = ['AMP_HeatGauge_%s%s' % (l, r) for l in 'GYR' for r in 'GYR'] + ['AMP_HeatGauge_Off']
CELL, ATLAS = 144, 1024

STRINGS = {
    'h4bd6bc35g3fcbg4845g9347gc8ff14189c55': {
        'English': 'Capsule Heat',
        'Russian': 'Нагрев капсул',
        'Ukrainian': 'Нагрів капсул',
    },
    'hcd431a3fg6ea0g4792g9c20g83a14f18cb7b': {
        'English': 'Shows on your portrait how a capsule will treat the rarity you pick. Left half: salvaging an item. '
                   'Right half: dusting its shard into a coin.<br>Green: the best chance there is. For dusting it is '
                   'a guaranteed 100%. For salvaging it is only 95%: AMP never guarantees a salvage, so even a green '
                   'left half can fail. Yellow: 50% or more. Red: below 50%.',
        'Russian': 'Показывает на портрете, как капсула поведёт себя с выбранной редкостью. Левая половина — разбор '
                   'предмета, правая — распыление его осколка в монету.<br>Зелёный — лучший возможный шанс. Для '
                   'распыления это гарантированные 100%. Для разбора — только 95%: AMP не гарантирует разбор, и даже '
                   'при зелёной левой половине он может сорваться. Жёлтый — 50% и выше, красный — меньше 50%.',
        'Ukrainian': 'Показує на портреті, як капсула поведеться з обраною рідкісністю. Ліва половина — розбір '
                     'предмета, права — розпилення його осколка на монету.<br>Зелений — найкращий можливий шанс. Для '
                     'розпилення це гарантовані 100%. Для розбору — лише 95%: AMP не гарантує розбір, і навіть за '
                     'зеленої лівої половини він може зірватися. Жовтий — 50% і вище, червоний — менше 50%.',
    },
    'h082c0a0bg673dg449dga171g084e175a2920': {
        'English': 'Track Uncommon', 'Russian': 'Следить: необычные', 'Ukrainian': 'Стежити: незвичайні'},
    'hc78f676eg859dg4963ga2f8g306744a6541f': {
        'English': 'Salvaging Uncommon items and dusting their shards into a Fey Coin.',
        'Russian': 'Разбор необычных предметов и распыление их осколков в фейскую монету.',
        'Ukrainian': 'Розбір незвичайних предметів і розпилення їхніх осколків на фейську монету.'},
    'h940ee33cg10abg4ef2g86e0g6ca057fe618c': {
        'English': 'Track Rare', 'Russian': 'Следить: редкие', 'Ukrainian': 'Стежити: рідкісні'},
    'h1a288415g2164g498cgb620g93a8507bed47': {
        'English': 'Salvaging Rare items and dusting their shards into a Shadowfell Coin.',
        'Russian': 'Разбор редких предметов и распыление их осколков в теневую монету.',
        'Ukrainian': 'Розбір рідкісних предметів і розпилення їхніх осколків на тіньову монету.'},
    'h763b93f1g89e3g4532gbb61g6df2bfe318e8': {
        'English': 'Track Very Rare', 'Russian': 'Следить: очень редкие', 'Ukrainian': 'Стежити: дуже рідкісні'},
    'h9822fd4eg51f7g4d49gb1e8g56d78c1f488d': {
        'English': 'Salvaging Very Rare items and dusting their shards into an Astral Coin.',
        'Russian': 'Разбор очень редких предметов и распыление их осколков в астральную монету.',
        'Ukrainian': 'Розбір дуже рідкісних предметів і розпилення їхніх осколків на астральну монету.'},
    'h88e07091gc5e2g45efg8310gf4a29f584f00': {
        'English': 'Track Legendary', 'Russian': 'Следить: легендарные', 'Ukrainian': 'Стежити: легендарні'},
    'h257fb607g029bg4d9dga77bg4da21a34c045': {
        'English': 'Salvaging Legendary items and dusting their shards into a Celestial Coin.',
        'Russian': 'Разбор легендарных предметов и распыление их осколков в небесную монету.',
        'Ukrainian': 'Розбір легендарних предметів і розпилення їхніх осколків на небесну монету.'},
    'hc6e5244dg1935g4e66g894dg1f220c279ad4': {
        'English': 'Hide Heat Gauge', 'Russian': 'Скрыть индикатор', 'Ukrainian': 'Сховати індикатор'},
    'h69ce64d2ga931g4b8eg9e27g3c08bee5b4df': {
        'English': 'Removes the capsule heat indicator from the portrait.',
        'Russian': 'Убирает индикатор нагрева капсул с портрета.',
        'Ukrainian': 'Прибирає індикатор нагріву капсул з портрета.'},
    'h409e73adg8869g41b1g934ag1f766ecfd636': {
        'English': 'Capsule Heat: Uncommon', 'Russian': 'Нагрев капсул: необычные',
        'Ukrainian': 'Нагрів капсул: незвичайні'},
    'h2d4e82c5gc271g433fg8d4eg24922e9c8e6f': {
        'English': 'Capsule Heat: Rare', 'Russian': 'Нагрев капсул: редкие', 'Ukrainian': 'Нагрів капсул: рідкісні'},
    'h6f76af81gab70g4ab3ga17bgb0f431e8c0b5': {
        'English': 'Capsule Heat: Very Rare', 'Russian': 'Нагрев капсул: очень редкие',
        'Ukrainian': 'Нагрів капсул: дуже рідкісні'},
    'h1fd61951g46f1g4516g8e15gce6198cd5d3b': {
        'English': 'Capsule Heat: Legendary', 'Russian': 'Нагрев капсул: легендарные',
        'Ukrainian': 'Нагрів капсул: легендарні'},
    'heb95a1c3g366dg4707ga039g34e4b636d12a': {
        'English': 'Salvage an item of this rarity: [1]%<br>Dust its shard into a coin: [2]%<br>Heat: salvage [3], '
                   'dust [4]. Each drops by 1 after a random 45–135 s. The salvage chance also rides a hidden wave '
                   'that shifts with every salvage.',
        'Russian': 'Разбор предмета этой редкости: [1]%<br>Распыление его осколка в монету: [2]%<br>Нагрев: разбор [3], '
                   'распыление [4]. Каждый снижается на 1 через случайные 45–135 с. Шанс разбора к тому же идёт '
                   'скрытой волной, которая сдвигается с каждым разбором.',
        'Ukrainian': 'Розбір предмета цієї рідкісності: [1]%<br>Розпилення його осколка на монету: [2]%<br>Нагрів: '
                     'розбір [3], розпилення [4]. Кожен знижується на 1 через випадкові 45–135 с. Шанс розбору до '
                     'того ж іде прихованою хвилею, яка зсувається з кожним розбором.'},
}


def version64(v):
    return (v[0] << 55) | (v[1] << 47) | (v[2] << 31)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def save_dds(img, path):
    """Saves an RGBA image as DXT5 with a full mip chain (Pillow writes only level 0)."""
    levels = []
    cur = img
    while True:
        buf = io.BytesIO()
        cur.save(buf, 'DDS', pixel_format='DXT5')
        data = buf.getvalue()
        expect = max(1, (cur.width + 3) // 4) * max(1, (cur.height + 3) // 4) * 16
        levels.append(data[128:128 + expect])
        if len(levels[-1]) != expect:
            raise RuntimeError('unexpected DXT5 size for %dx%d' % (cur.width, cur.height))
        if cur.width == 1 and cur.height == 1:
            break
        cur = cur.resize((max(1, cur.width // 2), max(1, cur.height // 2)), Image.LANCZOS)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(bytes(_header(img, len(levels))) + b''.join(levels))
    return len(levels)


def _header(img, mips):
    buf = io.BytesIO()
    img.save(buf, 'DDS', pixel_format='DXT5')
    h = bytearray(buf.getvalue()[:128])
    flags = struct.unpack_from('<I', h, 8)[0] | 0x20000          # DDSD_MIPMAPCOUNT
    struct.pack_into('<I', h, 8, flags)
    struct.pack_into('<I', h, 28, mips)
    caps = struct.unpack_from('<I', h, 108)[0] | 0x8 | 0x400000  # COMPLEX | MIPMAP
    struct.pack_into('<I', h, 108, caps)
    return h


def icon_image(name, size):
    l, r = ('N', 'N') if name.endswith('_Off') else (name[-2], name[-1])
    return make_icons.icon(size, l, r, VARIANT)


def atlas_lsx(uvs):
    nodes = ''.join(
        '                <node id="IconUV">\n'
        '                    <attribute id="MapKey" type="FixedString" value="%s"/>\n'
        '                    <attribute id="U1" type="float" value="%.8f"/>\n'
        '                    <attribute id="U2" type="float" value="%.8f"/>\n'
        '                    <attribute id="V1" type="float" value="%.8f"/>\n'
        '                    <attribute id="V2" type="float" value="%.8f"/>\n'
        '                </node>\n' % uv for uv in uvs)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<save>\n'
            '    <version major="4" minor="8" revision="0" build="500"/>\n'
            '    <region id="IconUVList">\n        <node id="root">\n            <children>\n' + nodes +
            '            </children>\n        </node>\n    </region>\n'
            '    <region id="TextureAtlasInfo">\n        <node id="root">\n            <children>\n'
            '                <node id="TextureAtlasIconSize">\n'
            '                    <attribute id="Height" type="int32" value="%d"/>\n'
            '                    <attribute id="Width" type="int32" value="%d"/>\n'
            '                </node>\n'
            '                <node id="TextureAtlasPath">\n'
            '                    <attribute id="Path" type="string" value="Assets/Textures/Icons/%s_Icons.dds"/>\n'
            '                    <attribute id="UUID" type="FixedString" value="%s"/>\n'
            '                </node>\n'
            '                <node id="TextureAtlasTextureSize">\n'
            '                    <attribute id="Height" type="int32" value="%d"/>\n'
            '                    <attribute id="Width" type="int32" value="%d"/>\n'
            '                </node>\n'
            '            </children>\n        </node>\n    </region>\n</save>\n'
            % (CELL, CELL, FOLDER, ATLAS_UUID, ATLAS, ATLAS))


def bank_lsx():
    return ('<?xml version="1.0" encoding="utf-8"?>\n<save>\n'
            '\t<version major="4" minor="8" revision="0" build="500" />\n'
            '\t<region id="TextureBank">\n\t\t<node id="TextureBank">\n\t\t\t<children>\n'
            '\t\t\t\t<node id="Resource">\n'
            '\t\t\t\t\t<attribute id="ID" type="FixedString" value="%(u)s" />\n'
            '\t\t\t\t\t<attribute id="Name" type="LSString" value="%(f)s_Icons" />\n'
            '\t\t\t\t\t<attribute id="SourceFile" type="LSString" value="Public/%(f)s/Assets/Textures/Icons/%(f)s_Icons.dds" />\n'
            '\t\t\t\t\t<attribute id="Template" type="FixedString" value="%(f)s_Icons" />\n'
            '\t\t\t\t\t<attribute id="Streaming" type="bool" value="True" />\n'
            '\t\t\t\t\t<attribute id="Type" type="int32" value="1" />\n'
            '\t\t\t\t\t<attribute id="SRGB" type="bool" value="False" />\n'
            '\t\t\t\t\t<attribute id="Width" type="int32" value="%(a)d" />\n'
            '\t\t\t\t\t<attribute id="Height" type="int32" value="%(a)d" />\n'
            '\t\t\t\t\t<attribute id="Depth" type="int32" value="1" />\n'
            '\t\t\t\t</node>\n\t\t\t</children>\n\t\t</node>\n\t</region>\n</save>\n'
            % dict(u=ATLAS_UUID, f=FOLDER, a=ATLAS))


def metadata_lsx(entries):
    objs = ''.join(
        '\t\t\t\t\t\t<node id="Object">\n'
        '\t\t\t\t\t\t\t<attribute id="MapKey" type="FixedString" value="%s" />\n'
        '\t\t\t\t\t\t\t<children>\n'
        '\t\t\t\t\t\t\t\t<node id="entries">\n'
        '\t\t\t\t\t\t\t\t\t<attribute id="h" type="int16" value="%d" />\n'
        '\t\t\t\t\t\t\t\t\t<attribute id="mipcount" type="int8" value="%d" />\n'
        '\t\t\t\t\t\t\t\t\t<attribute id="w" type="int16" value="%d" />\n'
        '\t\t\t\t\t\t\t\t</node>\n'
        '\t\t\t\t\t\t\t</children>\n'
        '\t\t\t\t\t\t</node>\n' % (key, size, mips, size) for key, size, mips in entries)
    return ('<?xml version="1.0" encoding="utf-8"?>\n<save>\n'
            '\t<version major="4" minor="8" revision="0" build="200" />\n'
            '\t<region id="config">\n\t\t<node id="config">\n\t\t\t<children>\n'
            '\t\t\t\t<node id="entries">\n\t\t\t\t\t<children>\n' + objs +
            '\t\t\t\t\t</children>\n\t\t\t\t</node>\n\t\t\t</children>\n\t\t</node>\n\t</region>\n</save>\n')


def meta_lsx():
    v = version64(VERSION)
    return '''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<save>
    <version major="4" minor="0" revision="9" build="331" />
    <region id="Config">
        <node id="root">
            <children>
                <node id="Dependencies" />
                <node id="ModuleInfo">
                    <attribute id="Author" type="LSString" value="%(author)s" />
                    <attribute id="CharacterCreationLevelName" type="FixedString" value="" />
                    <attribute id="Description" type="LSString" value="%(desc)s" />
                    <attribute id="Folder" type="LSString" value="%(folder)s" />
                    <attribute id="LobbyLevelName" type="FixedString" value="" />
                    <attribute id="MD5" type="LSString" value="" />
                    <attribute id="MainMenuBackgroundVideo" type="FixedString" value="" />
                    <attribute id="MenuLevelName" type="FixedString" value="" />
                    <attribute id="Name" type="LSString" value="%(name)s" />
                    <attribute id="NumPlayers" type="uint8" value="4" />
                    <attribute id="PhotoBooth" type="FixedString" value="" />
                    <attribute id="StartupLevelName" type="FixedString" value="" />
                    <attribute id="Tags" type="LSString" value="" />
                    <attribute id="Type" type="FixedString" value="Add-on" />
                    <attribute id="UUID" type="FixedString" value="%(uuid)s" />
                    <attribute id="Version64" type="int64" value="%(v)d" />
                    <children>
                        <node id="PublishVersion">
                            <attribute id="Version64" type="int64" value="%(v)d" />
                        </node>
                        <node id="TargetModes">
                            <children>
                                <node id="Target">
                                    <attribute id="Object" type="FixedString" value="Story" />
                                </node>
                            </children>
                        </node>
                    </children>
                </node>
            </children>
        </node>
    </region>
</save>
''' % dict(author=escape(AUTHOR), desc=escape(DESCRIPTION), folder=FOLDER, name=escape(NAME), uuid=MOD_UUID, v=v)


def convert(divine, lsx, lsf):
    subprocess.run([divine, '-g', 'bg3', '-a', 'convert-resource', '-s', lsx, '-d', lsf], check=True,
                   stdout=subprocess.DEVNULL)


def main():
    out_root, divine = sys.argv[1:3]
    src = os.path.join(out_root, 'src')
    if os.path.isdir(src):
        shutil.rmtree(src)
    shutil.copytree(os.path.join(HERE, 'src'), src)
    mods = os.path.join(src, 'Mods', FOLDER)
    pub = os.path.join(src, 'Public', FOLDER)

    # Icon atlas: 144 px cells, 7 per row, half-pixel inset like the AMP atlases.
    per_row = ATLAS // CELL
    atlas = Image.new('RGBA', (ATLAS, ATLAS), (0, 0, 0, 0))
    uvs, meta = [], []
    for i, name in enumerate(ICONS):
        x, y = (i % per_row) * CELL, (i // per_row) * CELL
        atlas.paste(icon_image(name, CELL), (x, y))
        uvs.append((name, (x + 0.5) / ATLAS, (x + CELL - 0.5) / ATLAS, (y + 0.5) / ATLAS, (y + CELL - 0.5) / ATLAS))
        m = save_dds(icon_image(name, 380), os.path.join(mods, 'GUI', 'Assets', 'Tooltips', 'Icons', name + '.DDS'))
        meta.append(('Assets/Tooltips/Icons/%s.png' % name, 380, m))
        m = save_dds(icon_image(name, 144),
                     os.path.join(mods, 'GUI', 'Assets', 'ControllerUIIcons', 'skills_png', name + '.DDS'))
        meta.append(('Assets/ControllerUIIcons/skills_png/%s.png' % name, 144, m))
    save_dds(atlas, os.path.join(pub, 'Assets', 'Textures', 'Icons', FOLDER + '_Icons.dds'))
    atlas.save(os.path.join(out_root, 'atlas_preview.png'))
    write(os.path.join(pub, 'GUI', FOLDER + '_Icons.lsx'), atlas_lsx(uvs))

    bank = os.path.join(pub, 'Content', '[PAK]_' + FOLDER, ATLAS_UUID + '.lsx')
    write(bank, bank_lsx())
    convert(divine, bank, bank[:-4] + '.lsf')
    os.remove(bank)

    md = os.path.join(mods, 'GUI', 'metadata.lsx')
    write(md, metadata_lsx(meta))
    convert(divine, md, md[:-4] + '.lsf')
    os.remove(md)

    for lang in ('English', 'Russian', 'Ukrainian'):
        rows = ''.join('\t<content contentuid="%s" version="1">%s</content>\n' % (h, escape(t[lang]))
                       for h, t in STRINGS.items())
        write(os.path.join(mods, 'Localization', lang, FOLDER + '.loca.xml'),
              '<?xml version="1.0" encoding="utf-8"?>\n<contentList>\n' + rows + '</contentList>\n')
    write(os.path.join(mods, 'meta.lsx'), meta_lsx())

    pak = os.path.join(out_root, FOLDER + '.pak')
    subprocess.run([divine, '-g', 'bg3', '-a', 'create-package', '-s', src, '-d', pak], check=True,
                   stdout=subprocess.DEVNULL)
    print('pak', pak, os.path.getsize(pak))


if __name__ == '__main__':
    main()
