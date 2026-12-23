set -e
cd /home/claude/deck
rm -rf un && python3 -c "import zipfile;zipfile.ZipFile('friend.pptx').extractall('un')"
python3 /mnt/skills/public/pptx/scripts/add_slide.py un/ slide17.xml --after slide17.xml >/dev/null
python3 /mnt/skills/public/pptx/scripts/add_slide.py un/ slide21.xml --after slide21.xml >/dev/null
python3 work/copy_notes.py 17 24
python3 work/copy_notes.py 21 25
for i in $(seq 26 39); do python3 /mnt/skills/public/pptx/scripts/add_slide.py un/ slide23.xml --after slide23.xml >/dev/null; python3 work/copy_notes.py 23 $i; done
for i in $(seq 40 44); do python3 /mnt/skills/public/pptx/scripts/add_slide.py un/ slide18.xml --after slide18.xml >/dev/null; python3 work/copy_notes.py 18 $i; done
python3 work/edit.py
cd un && rm -f ../out.pptx && zip -qXrDy ../out.pptx . && cd ..
python3 /mnt/skills/public/pptx/scripts/office/validate.py out.pptx --original friend.pptx 2>&1 | tail -3
