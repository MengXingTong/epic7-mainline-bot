"""Build a self-contained EXE from this checkout and validated offline runtimes."""
import argparse,hashlib,json,os,subprocess,tempfile,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parent
def digest(data):return hashlib.sha256(data).hexdigest()
def build(runtime_source,output,work,runtime_manifest=None):
    from build_portable import DAILY_ICONS,RELEASE_DATE,SOURCES,VERSION
    runtime_source=Path(runtime_source).resolve();output=Path(output).resolve();work=Path(work).resolve()
    if os.name!='nt':raise ValueError('此构建需要 Windows .NET Framework 4.x。')
    if any(p.drive.lower()=='c:' for p in (output,work)):raise ValueError('构建产物与暂存目录须在非 C 盘。')
    if output.exists():raise FileExistsError(output)
    work.mkdir(parents=True,exist_ok=True);output.parent.mkdir(parents=True,exist_ok=True)
    manifest=Path(runtime_manifest).resolve() if runtime_manifest else runtime_source/'SHA256SUMS.json'
    old=json.loads(manifest.read_text(encoding='utf-8-sig'))
    # Current source owns these explicit controls, not the old runtime snapshot.
    replaced={'assets/console.ico'}|{'assets/daily/'+name+'.png' for name in DAILY_ICONS}
    prior=json.loads((runtime_source/'BUILD_INFO.json').read_text(encoding='utf-8'))
    if not all((runtime_source/n).is_dir() for n in ('gui','runtime','vendor','assets')):raise ValueError('离线运行库不完整。')
    generated={'portable.json':json.dumps({'app':'第七史诗 · 行动控制台','version':VERSION,'platform':'Windows x64','offline':True},ensure_ascii=False).encode(),
               'BUILD_INFO.json':json.dumps({**{k:v for k,v in prior.items() if k in ('gui_python','gui_pillow','worker_python')},'version':VERSION,'built_date':RELEASE_DATE,'sources':list(SOURCES),'format':'single EXE with offline payload'},ensure_ascii=False).encode()}
    env=dict(os.environ,TEMP=str(work),TMP=str(work),TMPDIR=str(work))
    with tempfile.TemporaryDirectory(dir=work,prefix='exe-stage-') as td:
        td=Path(td);archive=td/'package.zip';checks={}
        with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
            def put(rel,buf):
                if rel in checks:raise ValueError('重复文件：'+rel)
                z.writestr(rel,buf);checks[rel]=digest(buf)
            for rel,expected in old.items():
                if rel in replaced or rel.split('/')[0] not in ('gui','runtime','vendor','assets'):continue
                if Path(rel).is_absolute() or '..' in Path(rel).parts:raise ValueError('非法运行库清单路径')
                buf=(runtime_source/rel).read_bytes()
                if digest(buf)!=expected:raise ValueError('原始运行库文件未通过校验：'+rel)
                put(rel,buf)
            for rel in SOURCES:put(rel,(ROOT/rel).read_bytes())
            put('assets/console.ico',(ROOT/'assets/console.ico').read_bytes())
            for name in DAILY_ICONS:
                p=ROOT/'assets/daily'/(name+'.png')
                from PIL import Image
                with Image.open(p) as im:
                    if im.width>64 or im.height>64:raise ValueError('非通用控件裁片：'+name)
                put(p.relative_to(ROOT).as_posix(),p.read_bytes())
            for n,b in generated.items():put(n,b)
            for n in ('THIRD_PARTY_NOTICES.txt','docs/V2_USER_GUIDE.md','docs/V2_VALIDATION.md'):put(n,(ROOT/n).read_bytes())
        (td/'files.sha256').write_text(''.join(f'{h}  {r}\n' for r,h in checks.items()),encoding='utf-8')
        assembly_info=td/'AssemblyInfo.cs'
        assembly_info.write_text(
            'using System.Reflection;\n'
            f'[assembly: AssemblyVersion("{VERSION}.0")]\n'
            f'[assembly: AssemblyFileVersion("{VERSION}.0")]\n'
            f'[assembly: AssemblyInformationalVersion("{VERSION}")]\n',
            encoding='utf-8',
        )
        compiler=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
        artifact=td/'Epic7-Assistant.exe'
        subprocess.run([str(compiler),'/nologo','/target:winexe','/platform:x64','/optimize+','/win32icon:'+str(ROOT/'assets/console.ico'),'/reference:System.Windows.Forms.dll','/reference:System.IO.Compression.dll','/reference:System.IO.Compression.FileSystem.dll','/resource:'+str(archive)+',package.zip','/resource:'+str(td/'files.sha256')+',files.sha256','/out:'+str(artifact),str(ROOT/'Epic7Launcher.cs'),str(assembly_info)],cwd=td,env=env,check=True)
        artifact.rename(output)
    print(json.dumps({'output':str(output),'bytes':output.stat().st_size,'sha256':digest(output.read_bytes()),'files':len(checks)},ensure_ascii=False))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--runtime-source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--work',type=Path,required=True);p.add_argument('--runtime-manifest',type=Path);a=p.parse_args();build(a.runtime_source,a.output,a.work,a.runtime_manifest)
