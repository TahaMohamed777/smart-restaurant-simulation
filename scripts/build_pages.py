"""Make the GitHub Pages artifact from the same frontend and Python engine."""
from argparse import ArgumentParser
from pathlib import Path
from shutil import copy2, copytree
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]

def build(destination):
    destination.mkdir(parents=True,exist_ok=True)
    for file in (ROOT/"frontend").iterdir():
        if file.suffix in {".html",".css",".js",".webp"}:
            copy2(file,destination/file.name)
    copytree(ROOT/"docs",destination/"docs",dirs_exist_ok=True)
    home = destination/"index.html"
    html = home.read_text(encoding="utf8")
    html = html.replace("<head>",'<head>\n  <meta name="mise-deployment" content="pages">',1)
    home.write_text(html,encoding="utf8")
    (destination/".nojekyll").touch()
    with ZipFile(destination/"simulation-engine.zip","w",compression=ZIP_DEFLATED) as engine:
        for source in sorted((ROOT/"backend").glob("*.py")):
            if source.name not in {"server.py","storage.py"}:
                engine.write(source,f"backend/{source.name}")
        engine.write(ROOT/"frontend/pages_api.py","frontend/pages_api.py")

if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("destination",type=Path)
    build(parser.parse_args().destination)
