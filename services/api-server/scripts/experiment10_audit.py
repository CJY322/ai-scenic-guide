"""Scan actual configured secrets without printing their values."""
import json
import subprocess
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.core.config import Settings

ROOT=Path(__file__).resolve().parents[3]
settings=Settings()
secrets=[v.encode() for v in (settings.dify_api_key,settings.dify_direct_app_api_key) if v]
def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT)
hits=[]; checked=0
objects={}
for line in git('rev-list','--objects','--all').decode('utf-8').splitlines():
    oid,_,path=line.partition(' ')
    if path: objects[oid]=path
request=('\n'.join(objects)+'\n').encode()
headers=subprocess.run(['git','cat-file','--batch-check'],input=request,cwd=ROOT,stdout=subprocess.PIPE,check=True).stdout
blobs=[line.split()[0].decode() for line in headers.splitlines() if line.split()[1]==b'blob']
packed=subprocess.run(['git','cat-file','--batch'],input=('\n'.join(blobs)+'\n').encode(),cwd=ROOT,stdout=subprocess.PIPE,check=True).stdout
offset=0
for oid in blobs:
    end=packed.index(b'\n',offset); size=int(packed[offset:end].split()[2]); offset=end+1
    blob=packed[offset:offset+size]; offset+=size+1; checked+=1
    if any(s in blob for s in secrets):hits.append({'scope':'git_history','path':objects[oid],'object':oid})
build=ROOT/'apps'/'visitor-web'/'dist'
build_count=0
if build.exists():
    for p in build.rglob('*'):
        if p.is_file():
            build_count+=1
            if any(s in p.read_bytes() for s in secrets):hits.append({'scope':'frontend_build','path':str(p.relative_to(ROOT))})
out=Path(__file__).resolve().parents[1]/'outputs'/'experiment10'
out.mkdir(parents=True,exist_ok=True)
result={'scope':'精确匹配本机配置的两把Dify密钥；Git全部可达历史blob和当前前端dist',
        'configured_secret_count':len(secrets),'git_blobs_checked':checked,'build_files_checked':build_count,'findings':hits,
        'dependency_review':{'python':'requirements.txt固定5项直接依赖版本；安装源需使用官方PyPI',
          'frontend':'package-lock.json记录解析版本与integrity；package.json仍使用兼容范围',
          'vulnerability_database_scan':'未执行在线CVE扫描，版本固定不等同于无漏洞'},
        'runtime':{'debug':False,'log_level':'INFO','upstream_wait_seconds':settings.dify_timeout_seconds,
                   'new_security_page':'仅loopback可用，非公网管理鉴权方案'}}
(out/'audit_results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(result,ensure_ascii=False))
