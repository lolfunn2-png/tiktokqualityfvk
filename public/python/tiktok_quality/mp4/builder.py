import struct

def build_box(box_type,content): return struct.pack('>I',8+len(content))+box_type.encode('latin-1')+content
def build_ftyp(brand='isom',minor_version=512,compatible='isomiso2avc1mp41'):
    return build_box('ftyp',brand.encode('latin-1')+struct.pack('>I',minor_version)+compatible.encode('latin-1'))
def build_free(): return struct.pack('>I',8)+b'free'
def build_mvhd(original_content,duration_ms):
    c=bytearray(original_content); struct.pack_into('>I',c,16,duration_ms); return build_box('mvhd',bytes(c))
def build_mdhd(original_content,duration=None,language=None):
    c=bytearray(original_content)
    if duration is not None: struct.pack_into('>I',c,16,duration)
    if language is not None: struct.pack_into('>H',c,20,language)
    return build_box('mdhd',bytes(c))
def build_tkhd(original_data,duration_ms=None):
    r=bytearray(original_data)
    if duration_ms is not None: struct.pack_into('>I',r,28,duration_ms)
    return bytes(r)
def build_hdlr(handler_type,name):
    c=struct.pack('>II',0,0)+handler_type+b'\x00'*12+name.encode('utf-8')+b'\x00'
    return build_box('hdlr',c)
def build_stts(entries): return build_box('stts',struct.pack('>II',0,len(entries))+b''.join(struct.pack('>II',c,d) for c,d in entries))
def build_stsc(entries): return build_box('stsc',struct.pack('>II',0,len(entries))+b''.join(struct.pack('>III',*e) for e in entries))
def build_stsz(sizes): return build_box('stsz',struct.pack('>III',0,0,len(sizes))+b''.join(struct.pack('>I',s) for s in sizes))
def build_stco(offsets): return build_box('stco',struct.pack('>II',0,len(offsets))+b''.join(struct.pack('>I',o) for o in offsets))
def build_stsd_video(fixed_fields,avcc,colr,pasp,btrt):
    content=fixed_fields+avcc+colr+pasp+btrt
    return build_box('stsd',struct.pack('>II',0,1)+struct.pack('>I',8+len(content))+b'avc1'+content)
def build_avcc(original_content,add_high_ext=True):
    if add_high_ext: original_content+=b'\xfd\xf8\xf8\x00'
    return build_box('avcC',original_content)
def build_btrt(buffer_size_db,max_bitrate,avg_bitrate): return build_box('btrt',struct.pack('>III',buffer_size_db,max_bitrate,avg_bitrate))
def build_udta_comment(comment):
    meta_hdlr=build_box('hdlr',struct.pack('>II',0,0)+b'mdir'+b'appl'+b'\x00'*8+b'\x00')
    data_box=build_box('data',struct.pack('>II',1,0)+comment.encode('utf-8'))
    cmt=struct.pack('>I',8+len(data_box))+b'\xa9cmt'+data_box
    ilst=build_box('ilst',cmt)
    return build_box('udta',build_box('meta',struct.pack('>I',0)+meta_hdlr+ilst))
