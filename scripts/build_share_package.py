"""Create a clean classmate ZIP with explicit runtime allowlists and hashes."""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
from html import unescape
import json
from pathlib import Path
import re
import shutil
import zipfile

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'.runtime/share-package-20261120'
FOLDER='知序_最新版_2026-11-20'
DIRECTORIES=('app','web','migrations','scripts','sql','tests','data','docs','materials')
ROOT_FILES=('README.md','PLAN.md','alembic.ini','.env.example','.gitignore','requirements.txt',
            'requirements.lock.txt','requirements.windows.lock.txt','启动知序.command',
            '数据库系统概论_知识点清单.md','数据库大作业工作计划.docx','数据准备与导入清单.md','系统测试用例表.xlsx')
EXCLUDE_FILES={'docs/live-ai-acceptance-20261118.json','materials/课程资料/网站导入结果.json'}


def digest(path):
    checksum=hashlib.sha256()
    with path.open('rb') as source:
        for block in iter(lambda:source.read(1024*1024),b''):checksum.update(block)
    return checksum.hexdigest()


def eligible(path):
    relative=path.relative_to(ROOT)
    if any(part in {'.git','__pycache__','.pytest_cache','.venv','.venv-win','node_modules'} for part in relative.parts):return False
    if path.name.startswith('~$') or path.name=='.DS_Store' or path.suffix=='.pyc':return False
    text=relative.as_posix()
    if text in EXCLUDE_FILES or text.startswith(('docs/screenshots/','materials/课程资料/网站验收/')):return False
    if text.startswith('docs/') and path.suffix=='.json':return False
    return True


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=ROOT.parents[1]/'分享包/知序_前后端完整版_2026-11-20.zip')
    parser.add_argument('--stage',type=Path,default=WORK/'stage')
    args=parser.parse_args()
    stage_parent=args.stage.resolve()
    stage=stage_parent/FOLDER
    if stage.exists():raise SystemExit('Staging already exists; choose a fresh build workspace, never overwrite a verified package')
    if args.output.exists():raise SystemExit('Output ZIP already exists; refusing to overwrite')
    stage.mkdir(parents=True)
    source_rows=[]
    def copy(path,dest=None):
        relative=dest or path.relative_to(ROOT)
        target=stage/relative;target.parent.mkdir(parents=True,exist_ok=True)
        before=digest(path);shutil.copy2(path,target)
        if digest(target)!=before or digest(path)!=before:raise RuntimeError('Source changed while packaging: '+str(relative))
        source_rows.append({'path':path.relative_to(ROOT).as_posix(),'sha256':before})
    for directory in DIRECTORIES:
        for path in sorted((ROOT/directory).rglob('*')):
            if path.is_file() and eligible(path):copy(path)
    for filename in ROOT_FILES:
        path=ROOT/filename
        if path.is_file():copy(path)
    # Only public teaching originals from the validated manifest enter .runtime.
    manifest=json.loads((ROOT/'data/course_library/attachments.json').read_text(encoding='utf-8'))
    originals=[entry for group in ('sources','attachments') for entry in manifest[group]]
    if len(originals)!=31:raise RuntimeError('Expected all31 original attachments')
    for entry in originals:
        key=entry['storage_key']
        if key!='shared-attachment-'+entry['sha256'] or not re.fullmatch(r'shared-attachment-[a-f0-9]{64}',key):
            raise RuntimeError('Unsafe attachment cache key')
        path=ROOT/'.runtime/materials'/key
        if path.stat().st_size!=entry['size'] or digest(path)!=entry['sha256']:raise RuntimeError('Attachment verification failed')
        copy(path)
    pg=ROOT/'.runtime/review-20261118/postgres/pgsql'
    for group in ('bin','lib','share'):
        for path in sorted((pg/group).rglob('*')):
            if path.is_file():copy(path)
    wheels=WORK/'wheelhouse'
    for path in sorted(wheels.glob('*.whl')):copy(path,Path('vendor/wheels-win-py312')/path.name)
    if len(list(wheels.glob('*.whl')))!=31:raise RuntimeError('Offline dependency wheelhouse incomplete')
    notice=WORK/'postgresql-license/legalnotice.html'
    copy(notice,Path('vendor/licenses/PostgreSQL-17.7-legalnotice.html'))
    legal=re.sub(r'<[^>]+>',' ',notice.read_text(encoding='utf-8'))
    legal=unescape(re.sub(r'[ \t]+',' ',legal))
    (stage/'vendor/licenses/PostgreSQL-17.7-LICENSE.txt').write_text(legal,encoding='utf-8')
    (stage/'vendor/README.md').write_text('便携PostgreSQL17.7来自官方Windows发行包，仅保留bin/lib/share，未附数据库数据。原始许可见licenses。\nPython wheels来自PyPI，供Windows x64 Python3.12离线安装，许可包含在各wheel的dist-info中。\n原发行地址：https://www.enterprisedb.com/download-postgresql-binaries\n',encoding='utf-8')
    command='@echo off\r\nchcp 65001 >nul\r\npushd "%~dp0"\r\npowershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\\start_share.ps1"\r\npopd\r\npause\r\n'
    for name in ('双击启动_同学版.cmd','启动新版演示.cmd','启动知序.cmd'):
        (stage/name).write_bytes(command.encode('ascii'))
    readme='''# 同学运行说明（2026-11-20最新版）

本包包含完整前端web、后端app、数据库迁移/SQL、测试、技术文档、预置课程文字、31份课件/教材附件、便携PostgreSQL17.7及Windows Python依赖离线包。最新功能包括自主注册、默认数据库课程、多课程、原附件下载、五种回答偏好/模型选择、标准陈氏ER图与PNG/SVG导出、根据近14天真实作答的推荐练习。

## Windows首次运行

1. 完整解压到固定文件夹（例如D:\\ZhiXu），不要在压缩包内直接运行。需要约1GB可用空间，首次创建Python环境和数据库还需额外空间。
2. 安装 **Python3.12 x64**：https://www.python.org/downloads/windows/ ，安装时保留py launcher；本包不含Python解释器。无需安装Node.js或另外安装PostgreSQL。
3. 双击 **双击启动_同学版.cmd**。首次自动建立虚拟环境、从随包离线wheels安装依赖、创建独立本机数据库并迁移初始化。等待终端出现Uvicorn运行信息。
4. 浏览器打开 **http://127.0.0.1:8002**。可注册自己的账号。团队共用测试账号为 `public`，请使用团队约定的固定测试口令。使用同一套服务时，共用账号中的测试记录对团队成员可见。新账号默认进入数据库系统概论。
5. 保持启动窗口运行。关闭窗口/按Ctrl+C停止网站，再次双击会保留本机学习数据。首次进入数据库课程会建立自己的资料记录，原附件已经随包提供。

## 在线AI

分享包不含原作者密钥、数据库账号记录、聊天或真实作答。没有API密钥时页面明确显示离线示例，无法进行任意在线答疑或新出题。

需要在线AI时，复制根目录`.env.example`并重命名为`.env`，在本机填写自己的`OPENAI_API_KEY`，保留`AI_MODE=auto`，重启启动窗口。不要把自己的`.env`再发给别人。默认模型为 GPT-6.2 Astra，可在浏览器右上角切换模型或检查连接。

## 数据与端口

同学版使用独立目录`%LOCALAPPDATA%\\ZhiXuShare20261120`、数据库端口55435、数据库study_assistant_demo，只监听127.0.0.1。不会复制原作者运行数据库。上传附件和本机密钥保存在解压目录`.runtime`。再次移动解压目录前应先停止专用数据库并备份；建议先选定固定位置。

8002被其他网站占用时，终端运行：
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/start_share.ps1 -Port 8005
```
然后打开http://127.0.0.1:8005。不要为解决占用而删除已有数据库。

## 功能边界

- 扫描教材PDF可打开/下载，尚未OCR，不进入AI检索；其他可解析课件保留文字片段与原附件。
- 陈氏图支持2～4个普通实体的教学示例；矩形实体、菱形联系、椭圆属性、标识属性下划线，普通示例单线。
- 推荐按当前账号/课程近14天每题最近一次已评分客观作答计算；没有作答就会提示记录不足。至少3道题、正确率低于70%优先巩固，小样本只建议复习。简答/绘图/离线和未评分导入题不计入正确率。
- 28题核验题库保留在`materials/待导入题库`，可在“我的题库”导入，非复制旧账号已导入的数据。
- 本包是同学间本机运行版；源码可继续修改。macOS/Linux源码入口见README，但随包PostgreSQL二进制和离线wheel仅适用于Windows x64。

根目录`分享包文件清单.json`记录文件SHA256；`版本说明.json`记录本次功能与测试。docs里的旧日期报告/验收材料是历史记录，当前功能以本文和最新API说明为准。
'''
    (stage/'先看这里_同学运行说明.md').write_text(readme,encoding='utf-8')
    original=(stage/'README.md').read_text(encoding='utf-8')
    (stage/'README.md').write_text('> **同学分享版入口：先阅读[同学运行说明](先看这里_同学运行说明.md)，双击“双击启动_同学版.cmd”。随包含离线依赖与便携PostgreSQL，首次仍需Python3.12 x64。下文保留开发环境的说明。**\n\n'+original,encoding='utf-8')
    # Historical benchmark commands contain a long local test signing secret.
    # Keep the reproducible command while replacing the old sample value.
    performance=stage/'docs/PERFORMANCE.md'
    if performance.is_file():
        text=performance.read_text(encoding='utf-8')
        text=re.sub(r"(\$env:APP_SECRET\s*=\s*)'[^']*'",r"\1'benchmark-local-only'",text)
        performance.write_text(text,encoding='utf-8')
    with (stage/'先看这里_同学运行说明.md').open('a',encoding='utf-8') as output:
        output.write('\n若启动PostgreSQL提示缺少VCRUNTIME140/MSVCP140等DLL，请安装微软官方Visual C++ x64运行库：https://aka.ms/vs/17/release/vc_redist.x64.exe ，再重新启动。\n')
    version={'packaged_at':'2026-11-20','package':'classmate_frontend_backend_full',
             'database_schema':'007','business_tables':17,'latest_backend_tests':270,'latest_frontend_tests':62,
             'original_attachments':31,'attachment_bytes':sum(r['size'] for r in originals),
             'python_required':'3.12 x64','postgresql_bundled':'17.7 Windows x64','offline_dependency_wheels':31,
             'personal_database_included':False,'api_keys_included':False,
             'features':['自主注册及账号课程隔离','默认数据库课程与预置课件原附件','五种回答偏好与真实模型选择','标准陈氏ER图及SVG/PNG导出','根据真实作答记忆推荐专项练习']}
    (stage/'版本说明.json').write_text(json.dumps(version,ensure_ascii=False,indent=2),encoding='utf-8')
    rows=[]
    forbidden=[];token_findings=[]
    for path in sorted(stage.rglob('*')):
        if not path.is_file():continue
        relative=path.relative_to(stage).as_posix()
        if path.name=='.env' or path.name=='secret' or path.suffix in {'.dump','.pyc'} or any(part in {'__pycache__','.venv','.venv-win','postgres-data','pg_wal'} for part in path.relative_to(stage).parts):forbidden.append(relative)
        if relative.startswith('.runtime/') and not (relative.startswith('.runtime/materials/shared-attachment-') or relative.startswith('.runtime/review-20261118/postgres/pgsql/')):forbidden.append(relative)
        if path.suffix in {'.py','.js','.md','.json','.csv','.txt','.sql','.ps1','.ini','.example'} and path.stat().st_size<3000000:
            text=path.read_text(encoding='utf-8-sig',errors='replace')
            if re.search(r'\bsk-[A-Za-z0-9_-]{20,}',text) or re.search(r'(?:OPENAI_API_KEY|DEEPSEEK_API_KEY|APP_SECRET)\s*=\s*[\"\x27]?[A-Za-z0-9_-]{24,}',text):token_findings.append(relative)
        rows.append({'path':relative,'size':path.stat().st_size,'sha256':digest(path)})
    if forbidden or token_findings:raise RuntimeError(json.dumps({'forbidden_paths':forbidden,'possible_secret_files':token_findings}))
    (stage/'分享包文件清单.json').write_text(json.dumps({'files':rows,'file_count':len(rows),'bytes':sum(r['size'] for r in rows)},ensure_ascii=False,indent=2),encoding='utf-8')
    # Recheck source snapshot so files edited during packaging cannot be called latest.
    for row in source_rows:
        if digest(ROOT/row['path'])!=row['sha256']:raise RuntimeError('Source changed after copy: '+row['path'])
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(args.output,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as archive:
        for path in sorted(stage.rglob('*')):
            if path.is_file():archive.write(path,Path(FOLDER)/path.relative_to(stage))
    checksum=digest(args.output)
    args.output.with_suffix('.sha256.txt').write_text(checksum+'  '+args.output.name+'\n',encoding='utf-8')
    result={'status':'built','zip':str(args.output.resolve()),'sha256':checksum,'zip_bytes':args.output.stat().st_size,
            'stage':str(stage),'files':len(rows)+1,'attachment_count':len(originals),'forbidden_paths':0,'token_findings':0}
    (WORK/'build-results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    (WORK/'source-snapshot.json').write_text(json.dumps(source_rows,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':main()
