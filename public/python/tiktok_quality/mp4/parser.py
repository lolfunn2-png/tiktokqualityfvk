import struct

def read_u32(data, offset): return struct.unpack('>I', data[offset:offset+4])[0]
def read_u16(data, offset): return struct.unpack('>H', data[offset:offset+2])[0]

def find_box(data, box_type, offset=0, end=None):
    if end is None: end=len(data)
    pos=offset
    while pos+8<=end:
        size=read_u32(data,pos); typ=data[pos+4:pos+8].decode('latin-1')
        if size<8 or pos+size>end: break
        if typ==box_type: return pos,size
        pos+=size
    return None,None

def find_box_path(data,path,offset=0,end=None):
    if end is None: end=len(data)
    current_offset,current_end=offset,end
    for i,box_type in enumerate(path):
        pos=current_offset
        while pos+8<=current_end:
            size=read_u32(data,pos); typ=data[pos+4:pos+8].decode('latin-1')
            if size<8 or pos+size>current_end: break
            if typ==box_type:
                if i==len(path)-1: return pos,size
                current_offset,current_end=pos+8,pos+size
                break
            pos+=size
        else: return None,None
        if pos+8>current_end and i<len(path)-1: return None,None
    return None,None

def find_track_by_handler(data,moov_offset,moov_size,handler):
    pos=moov_offset+8; end=moov_offset+moov_size
    while pos+8<=end:
        size=read_u32(data,pos); typ=data[pos+4:pos+8].decode('latin-1')
        if size<8 or pos+size>end: break
        if typ=='trak':
            hp,_=find_box_path(data,['mdia','hdlr'],pos+8,pos+size)
            if hp is not None and data[hp+16:hp+20]==handler: return pos,size
        pos+=size
    return None,None

def parse_stts(data,offset):
    n=read_u32(data,offset+12)
    return [(read_u32(data,offset+16+i*8),read_u32(data,offset+20+i*8)) for i in range(n)]
def parse_stsz(data,offset):
    uniform=read_u32(data,offset+12); count=read_u32(data,offset+16)
    return [uniform]*count if uniform else [read_u32(data,offset+20+i*4) for i in range(count)]
def parse_stsc(data,offset):
    n=read_u32(data,offset+12)
    return [(read_u32(data,offset+16+i*12),read_u32(data,offset+20+i*12),read_u32(data,offset+24+i*12)) for i in range(n)]
def parse_stco(data,offset):
    n=read_u32(data,offset+12)
    return [read_u32(data,offset+16+i*4) for i in range(n)]
def parse_nalu_list(sample_data):
    out=[]; pos=0
    while pos+4<=len(sample_data):
        n=read_u32(sample_data,pos)
        if pos+4+n>len(sample_data): break
        typ=sample_data[pos+4]&0x1f
        out.append((typ,n,sample_data[pos:pos+4+n])); pos+=4+n
    return out
