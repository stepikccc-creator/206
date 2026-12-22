from game import icon, pg, ROOT
import struct
from io import BytesIO
s=icon()
mem=BytesIO()
pg.image.save(s,mem,'icon.png')
data=mem.getvalue()
assert data.startswith(b'\x89PNG')
(ROOT/'door.ico').write_bytes(struct.pack('<HHHBBBBHHII',0,1,1,64,64,0,0,1,32,len(data),22)+data)
