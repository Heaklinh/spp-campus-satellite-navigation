"""Give a duplicated slide its own notes page (copied from the source slide's notes)."""
import re, shutil, sys
U = "/home/claude/deck/un/ppt/"
def copy_notes(src, dst):
    shutil.copy(U + f"notesSlides/notesSlide{src}.xml", U + f"notesSlides/notesSlide{dst}.xml")
    r = open(U + f"notesSlides/_rels/notesSlide{src}.xml.rels").read()
    r = r.replace(f"../slides/slide{src}.xml", f"../slides/slide{dst}.xml")
    open(U + f"notesSlides/_rels/notesSlide{dst}.xml.rels", "w").write(r)
    sr = open(U + f"slides/_rels/slide{dst}.xml.rels").read()
    sr = re.sub(r'<Relationship [^>]*notesSlide[^>]*/>', '', sr)
    ids = [int(x) for x in re.findall(r'Id="rId(\d+)"', sr)]
    rel = (f'<Relationship Id="rId{max(ids) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
           f'relationships/notesSlide" Target="../notesSlides/notesSlide{dst}.xml"/>')
    open(U + f"slides/_rels/slide{dst}.xml.rels", "w").write(sr.replace("</Relationships>", rel + "</Relationships>"))
    ct = open(U + "../[Content_Types].xml").read()
    ov = (f'<Override PartName="/ppt/notesSlides/notesSlide{dst}.xml" '
          f'ContentType="application/vnd.openxmlformats-officedocument.presentationml.notesSlide+xml"/>')
    if ov not in ct:
        open(U + "../[Content_Types].xml", "w").write(ct.replace("</Types>", ov + "</Types>"))
copy_notes(int(sys.argv[1]), int(sys.argv[2]))
