"""打包只包含验收需要的文件。私人素材由离线助手在本人浏览器中加入。"""
import json,base64,zlib,sys,re,shutil
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from config import ROOT
D=ROOT/"delivery"
OUTPUT=ROOT.parent/"ready"
PROJECT=OUTPUT/"课程任务统一管理平台"
EXCLUDE={"capture_ui","signup","data_model","export_docx","export_docx_template","export_html","export_pdf","renumber_report","renumber_to_template"}
def select():
    for s in ["README.md","report.md","report.docx","report.pdf","requirements.txt","ai_log.md","启动平台.cmd",".streamlit/config.toml","tests/test_hub.py"]:
        yield ROOT/s
    for path in sorted((ROOT/"src").glob("*.py")):
        if path.stem not in EXCLUDE:yield path
    for pattern in ["data/raw/*.pdf","data/raw/2026-2027选课课程表.xlsx","outputs/*.json","outputs/case_comparison.csv","outputs/figures/*_panels.png","outputs/figures/live_*.png","outputs/figures/daily_load.png","outputs/figures/exam_calendar.png","outputs/figures/type_distribution.png","outputs/figures/cause_distribution.png","outputs/figures/major_load_compare.png"]:
        yield from sorted(ROOT.glob(pattern))
    for name in "all_tasks course_catalog course_catalog_2026_2027 major_samples mock_tasks personal_courses_demo personal_tasks personal_tasks_demo real_exams wrong_questions".split():
        yield ROOT/"data"/"processed"/(name+".csv")

def encode(data):
    return base64.b64encode(data).decode()

def main():
    paths=list(select())
    packed=[]
    for path in paths:
        key=path.relative_to(ROOT)
        dest=PROJECT/key
        dest.parent.mkdir(exist_ok=True,parents=True)
        shutil.copy2(path,dest)
        if key.name=="ai_log.md":continue
        data=path.read_bytes()
        packed.append([key.as_posix(),len(data),zlib.crc32(data),encode(zlib.compress(data,9)[2:-4])])
    log=(ROOT/"ai_log.md").read_text(encoding="utf8")
    rounds=re.findall(r"^## \d+　(.+)\n\n([^\n]+)",log,re.M)
    if len(rounds)!=5:raise ValueError("日志应有五个主题")
    guide=json.loads((D/"narration.json").read_text(encoding="utf8"))
    template=(D/"assistant.template").read_text(encoding="utf8")
    for key,data in zip(["ROUNDS","SCRIPT","FILES"],[rounds,guide,packed]):
        template=template.replace("__"+key+"__",json.dumps(data,ensure_ascii=False).replace("</","<\\/"))
    template=template.replace("__VIDEO__",encode((D/"screen.mp4").read_bytes()))
    tool=OUTPUT/"提交助手.html"
    tool.write_text(template,encoding="utf8")
    intro=OUTPUT/"先读我.txt"
    intro.write_text("请先完整解压，在电脑 Chrome 或 Edge 中双击「提交助手.html」。\n\n工程已附报告和实际运行截图。还需本人填写学号，按五个主题选取真实对话，为实录画面配音或导入本人自述视频。工具只在本机运行。\n\n生成的学号_姓名_课程任务统一管理平台.zip 才是最终提交物。下载包里的课程工程供核对和试跑，提交助手使用打包时的同版快照。若手动修改过工程，请在生成的提交包内同步替换。\n\n通过微信文件收集提交，截止时间为2027年1月7日中午12点。",encoding="utf-8-sig")
    guidepath=OUTPUT/"录屏讲稿.txt"
    guidepath.write_text("实录 97 秒。请按自己的理解调整语速与表达。\n\n"+"\n\n".join(f"{n} 秒　{line}" for n,line in guide),encoding="utf-8-sig")
    handoff=OUTPUT/"协作交接.md"
    shutil.copy2(D/"协作交接.md",handoff)
    with ZipFile(D/"course-hub.zip","w",compression=ZIP_DEFLATED,compresslevel=8) as z:
        for path in [intro,tool,guidepath,handoff]+[PROJECT/p.relative_to(ROOT) for p in paths]:
            z.write(path,path.relative_to(OUTPUT).as_posix())
    print("工程文件",len(paths),"交付大小",(D/"course-hub.zip").stat().st_size)
if __name__=="__main__":main()
