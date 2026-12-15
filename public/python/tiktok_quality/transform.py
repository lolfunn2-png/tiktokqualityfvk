import struct
from .mp4.parser import (find_box,find_box_path,find_track_by_handler,parse_stco,parse_stsz,parse_stsc,parse_stts,parse_nalu_list,read_u32)
from .mp4.builder import (build_box,build_ftyp,build_free,build_mvhd,build_mdhd,build_tkhd,build_hdlr,build_stts,build_stsc,build_stsz,build_stco,build_stsd_video,build_avcc,build_btrt,build_udta_comment)

PADDING_NAL=b'\x00\x00\x00\x04\x00\x00\x00\x00'
PADDING_SIZE=8
KEEP_NALU_TYPES={1,5}
LANG_UND=0x55c4

def _need(pos,size,label):
    if pos is None or size is None: raise ValueError('MP4 tidak didukung: box '+label+' tidak ditemukan.')

def transform(input_path,output_path,multiplier=10,comment='TK8vY5VqBA6hUlo1yuGvNA',verbose=False):
    if not isinstance(multiplier,int) or multiplier<2 or multiplier>20: raise ValueError('Multiplier harus antara 2x dan 20x.')
    with open(input_path,'rb') as f: data=f.read()
    moov_pos,moov_size=find_box(data,'moov'); mdat_pos,mdat_size=find_box(data,'mdat')
    _need(moov_pos,moov_size,'moov'); _need(mdat_pos,mdat_size,'mdat')
    if mdat_pos+mdat_size>len(data): raise ValueError('Box mdat rusak atau terpotong.')
    mdat_data_start=mdat_pos+8
    vt_pos,vt_size=find_track_by_handler(data,moov_pos,moov_size,b'vide')
    _need(vt_pos,vt_size,'video track')
    vt_start,vt_end=vt_pos+8,vt_pos+vt_size
    stbl_pos,stbl_size=find_box_path(data,['mdia','minf','stbl'],vt_start,vt_end); _need(stbl_pos,stbl_size,'video stbl')
    sb_start,sb_end=stbl_pos+8,stbl_pos+stbl_size
    stco_pos,_=find_box(data,'stco',sb_start,sb_end); stsz_pos,_=find_box(data,'stsz',sb_start,sb_end)
    stsc_pos,_=find_box(data,'stsc',sb_start,sb_end); stts_pos,_=find_box(data,'stts',sb_start,sb_end)
    stsd_pos,stsd_size=find_box(data,'stsd',sb_start,sb_end); _need(stco_pos,1,'stco'); _need(stsz_pos,1,'stsz'); _need(stsc_pos,1,'stsc'); _need(stts_pos,1,'stts'); _need(stsd_pos,stsd_size,'stsd')
    stss_pos,stss_size=find_box(data,'stss',sb_start,sb_end); sdtp_pos,sdtp_size=find_box(data,'sdtp',sb_start,sb_end); ctts_pos,ctts_size=find_box(data,'ctts',sb_start,sb_end)
    video_chunks=parse_stco(data,stco_pos); video_sizes=parse_stsz(data,stsz_pos); video_stsc=parse_stsc(data,stsc_pos); video_stts=parse_stts(data,stts_pos)
    if not video_chunks or not video_sizes or not video_stts: raise ValueError('Tabel sampel video kosong atau tidak didukung.')
    orig_frames=len(video_sizes); time_delta=video_stts[0][1]
    if time_delta<=0: raise ValueError('Timing video tidak valid.')
    pad_count=orig_frames*(multiplier-1); total_frames=orig_frames+pad_count
    if total_frames>2_000_000: raise ValueError('Video terlalu panjang untuk diproses di browser dengan multiplier ini.')
    v_mdhd_pos,v_mdhd_size=find_box_path(data,['mdia','mdhd'],vt_start,vt_end); _need(v_mdhd_pos,v_mdhd_size,'video mdhd')
    v_timescale=read_u32(data,v_mdhd_pos+20); v_duration=read_u32(data,v_mdhd_pos+24)
    if v_timescale==0: raise ValueError('Timescale video tidak valid.')
    v_duration_sec=v_duration/v_timescale
    first_off,first_size=video_chunks[0],video_sizes[0]
    if first_off<mdat_data_start or first_off+first_size>mdat_pos+mdat_size: raise ValueError('Offset sampel video berada di luar mdat.')
    first_sample=data[first_off:first_off+first_size]
    nalus=parse_nalu_list(first_sample)
    kept=[d for t,_,d in nalus if t in KEEP_NALU_TYPES]
    new_first=b''.join(kept) if kept else first_sample
    new_first_size=len(new_first); sei_removed=first_size-new_first_size

    at_pos,at_size=find_track_by_handler(data,moov_pos,moov_size,b'soun'); has_audio=at_pos is not None
    if has_audio:
        at_start,at_end=at_pos+8,at_pos+at_size
        a_stbl_pos,a_stbl_size=find_box_path(data,['mdia','minf','stbl'],at_start,at_end); _need(a_stbl_pos,a_stbl_size,'audio stbl')
        a_sb_start,a_sb_end=a_stbl_pos+8,a_stbl_pos+a_stbl_size
        a_stco_pos,_=find_box(data,'stco',a_sb_start,a_sb_end); a_stsz_pos,a_stsz_size=find_box(data,'stsz',a_sb_start,a_sb_end)
        a_stsc_pos,a_stsc_size=find_box(data,'stsc',a_sb_start,a_sb_end); a_stts_pos,_=find_box(data,'stts',a_sb_start,a_sb_end)
        a_stsd_pos,a_stsd_size=find_box(data,'stsd',a_sb_start,a_sb_end); a_sgpd_pos,a_sgpd_size=find_box(data,'sgpd',a_sb_start,a_sb_end); a_sbgp_pos,a_sbgp_size=find_box(data,'sbgp',a_sb_start,a_sb_end)
        for p,n in [(a_stco_pos,'audio stco'),(a_stsz_pos,'audio stsz'),(a_stsc_pos,'audio stsc'),(a_stts_pos,'audio stts'),(a_stsd_pos,'audio stsd')]: _need(p,1,n)
        audio_chunks=parse_stco(data,a_stco_pos); audio_sizes=parse_stsz(data,a_stsz_pos); audio_stts=parse_stts(data,a_stts_pos)
        a_mdhd_pos,a_mdhd_size=find_box_path(data,['mdia','mdhd'],at_start,at_end); _need(a_mdhd_pos,a_mdhd_size,'audio mdhd')
        a_timescale=read_u32(data,a_mdhd_pos+20)
        a_elst_pos,_=find_box_path(data,['edts','elst'],at_start,at_end)
        if a_elst_pos is None: raise ValueError('Audio edit list tidak didukung oleh transformasi ini.')
        a_elst_seg_dur=read_u32(data,a_elst_pos+16); a_elst_media_time=read_u32(data,a_elst_pos+20)
        new_audio_dur_ms=a_elst_seg_dur; new_audio_dur=new_audio_dur_ms*a_timescale//1000
        a_delta=audio_stts[0][1]; a_count=len(audio_sizes); target_stts=new_audio_dur+a_elst_media_time
        main_n=a_count-1; last_delta=target_stts-main_n*a_delta
        if 0<last_delta<=a_delta: new_a_stts=[(main_n,a_delta),(1,last_delta)]
        else:
            new_a_stts=audio_stts; new_audio_dur=read_u32(data,a_mdhd_pos+24); new_audio_dur_ms=new_audio_dur*1000//a_timescale
        total_a_bytes=sum(audio_sizes); old_a_ticks=sum(c*d for c,d in audio_stts); new_a_ticks=sum(c*d for c,d in new_a_stts)
        if not old_a_ticks or not new_a_ticks: raise ValueError('Timing audio tidak valid.')
        old_a_br=total_a_bytes*8*a_timescale//old_a_ticks; new_a_br=total_a_bytes*8*a_timescale//new_a_ticks

    mdat_before=data[mdat_data_start:first_off]; mdat_after=data[first_off+first_size:mdat_pos+mdat_size]
    new_mdat_content=mdat_before+new_first+mdat_after+PADDING_NAL
    if len(new_mdat_content)+8>0xffffffff: raise ValueError('Ukuran MP4 melebihi batas format 32-bit.')
    new_mdat=struct.pack('>I',8+len(new_mdat_content))+b'mdat'+new_mdat_content
    ftyp=build_ftyp(); free=build_free()
    mvhd_pos,mvhd_size=find_box(data,'mvhd',moov_pos+8,moov_pos+moov_size); _need(mvhd_pos,mvhd_size,'mvhd')
    mvhd_content=data[mvhd_pos+8:mvhd_pos+mvhd_size]
    v_tkhd_pos,_=find_box(data,'tkhd',vt_start,vt_end); _need(v_tkhd_pos,1,'video tkhd')
    v_tkhd_dur_ms=read_u32(data,v_tkhd_pos+28); new_mvhd_dur=max(v_tkhd_dur_ms,new_audio_dur_ms) if has_audio else v_tkhd_dur_ms
    mvhd=build_mvhd(mvhd_content,new_mvhd_dur)
    video_tkhd=data[vt_start:vt_start+read_u32(data,vt_start)]
    edts_pos,edts_size=find_box(data,'edts',vt_start,vt_end); video_edts=data[edts_pos:edts_pos+edts_size] if edts_pos is not None else b''
    video_mdhd=data[v_mdhd_pos:v_mdhd_pos+v_mdhd_size]
    v_hdlr_pos,v_hdlr_size=find_box_path(data,['mdia','hdlr'],vt_start,vt_end); _need(v_hdlr_pos,v_hdlr_size,'video hdlr'); video_hdlr=data[v_hdlr_pos:v_hdlr_pos+v_hdlr_size]
    vmhd_pos,vmhd_size=find_box_path(data,['mdia','minf','vmhd'],vt_start,vt_end); dinf_pos,dinf_size=find_box_path(data,['mdia','minf','dinf'],vt_start,vt_end)
    _need(vmhd_pos,vmhd_size,'vmhd'); _need(dinf_pos,dinf_size,'dinf')
    video_vmhd=data[vmhd_pos:vmhd_pos+vmhd_size]; video_dinf=data[dinf_pos:dinf_pos+dinf_size]
    stsd_content=data[stsd_pos+8:stsd_pos+stsd_size]
    if len(stsd_content)<94: raise ValueError('Video sample description terlalu pendek.')
    avc1_fixed=stsd_content[16:94]
    avcc_rel=stsd_content.find(b'avcC')
    if avcc_rel<4: raise ValueError('Codec bukan AVC/H.264 dengan avcC yang didukung.')
    avcc_start=avcc_rel-4; avcc_orig_size=read_u32(stsd_content,avcc_start)
    avcc_new=build_avcc(stsd_content[avcc_start+8:avcc_start+avcc_orig_size])
    colr_box=b''; colr_rel=stsd_content.find(b'colr')
    if colr_rel>=4:
        cs=colr_rel-4; colr_box=stsd_content[cs:cs+read_u32(stsd_content,cs)]
    pasp_box=b''; pasp_rel=stsd_content.find(b'pasp')
    if pasp_rel>=4:
        ps=pasp_rel-4; pasp_box=stsd_content[ps:ps+read_u32(stsd_content,ps)]
    total_v_bytes=sum(video_sizes)-first_size+new_first_size
    new_v_avg_br=int(total_v_bytes*8/v_duration_sec) if v_duration_sec else 0
    btrt_rel=stsd_content.find(b'btrt'); max_br=read_u32(stsd_content,btrt_rel+8) if btrt_rel>=0 else new_v_avg_br
    btrt_new=build_btrt(0,max_br,new_v_avg_br)
    video_stsd_new=build_stsd_video(avc1_fixed,avcc_new,colr_box,pasp_box,btrt_new)
    video_stts_new=build_stts([(orig_frames,time_delta),(pad_count,time_delta)])
    video_stss=data[stss_pos:stss_pos+stss_size] if stss_pos is not None else b''
    video_sdtp=data[sdtp_pos:sdtp_pos+sdtp_size] if sdtp_pos is not None else b''
    video_ctts=data[ctts_pos:ctts_pos+ctts_size] if ctts_pos is not None else b''
    video_stsc_new=build_stsc(list(video_stsc)+[(len(video_chunks)+1,1,1)])
    video_stsz_new=build_stsz([new_first_size]+video_sizes[1:]+[PADDING_SIZE]*pad_count)
    v_stco_ph_size=16+(len(video_chunks)+pad_count)*4
    v_stco_ph=struct.pack('>I',v_stco_ph_size)+b'stco'+b'\x00'*(v_stco_ph_size-8)
    v_stbl_parts=[video_stsd_new,video_stts_new]
    if video_stss: v_stbl_parts.append(video_stss)
    if video_sdtp: v_stbl_parts.append(video_sdtp)
    if video_ctts: v_stbl_parts.append(video_ctts)
    v_stbl_parts += [video_stsc_new,video_stsz_new,v_stco_ph]
    video_stbl=build_box('stbl',b''.join(v_stbl_parts)); video_minf=build_box('minf',video_vmhd+video_dinf+video_stbl)
    video_mdia=build_box('mdia',video_mdhd+video_hdlr+video_minf); video_trak=build_box('trak',video_tkhd+video_edts+video_mdia)
    if has_audio:
        a_tkhd_pos,a_tkhd_size=find_box(data,'tkhd',at_start,at_end); audio_tkhd=build_tkhd(data[a_tkhd_pos:a_tkhd_pos+a_tkhd_size],new_audio_dur_ms)
        a_edts_pos,a_edts_size=find_box(data,'edts',at_start,at_end); audio_edts=data[a_edts_pos:a_edts_pos+a_edts_size] if a_edts_pos is not None else b''
        audio_mdhd=build_mdhd(data[a_mdhd_pos+8:a_mdhd_pos+a_mdhd_size],duration=new_audio_dur,language=LANG_UND)
        audio_hdlr=build_hdlr(b'soun','SoundHandler')
        smhd_pos,smhd_size=find_box_path(data,['mdia','minf','smhd'],at_start,at_end); a_dinf_pos,a_dinf_size=find_box_path(data,['mdia','minf','dinf'],at_start,at_end)
        _need(smhd_pos,smhd_size,'smhd'); _need(a_dinf_pos,a_dinf_size,'audio dinf')
        audio_smhd=data[smhd_pos:smhd_pos+smhd_size]; audio_dinf=data[a_dinf_pos:a_dinf_pos+a_dinf_size]
        audio_stsd=bytearray(data[a_stsd_pos:a_stsd_pos+a_stsd_size]); old_br=struct.pack('>I',old_a_br); new_br=struct.pack('>I',new_a_br); p=0
        while True:
            idx=audio_stsd.find(old_br,p)
            if idx<0: break
            audio_stsd[idx:idx+4]=new_br; p=idx+4
        audio_stsd=bytes(audio_stsd); audio_stts_new=build_stts(new_a_stts)
        audio_stsc=data[a_stsc_pos:a_stsc_pos+a_stsc_size]; audio_stsz=data[a_stsz_pos:a_stsz_pos+a_stsz_size]
        a_sgpd=data[a_sgpd_pos:a_sgpd_pos+a_sgpd_size] if a_sgpd_pos is not None else b''
        a_sbgp=data[a_sbgp_pos:a_sbgp_pos+a_sbgp_size] if a_sbgp_pos is not None else b''
        audio_stbl=build_box('stbl',audio_stsd+audio_stts_new+audio_stsc+audio_stsz+build_stco([0]*len(audio_chunks))+a_sgpd+a_sbgp)
        audio_minf=build_box('minf',audio_smhd+audio_dinf+audio_stbl); audio_mdia=build_box('mdia',audio_mdhd+audio_hdlr+audio_minf)
        audio_trak=build_box('trak',audio_tkhd+audio_edts+audio_mdia)
    else: audio_trak=b''
    udta=build_udta_comment(comment); moov=build_box('moov',mvhd+video_trak+audio_trak+udta); moov_size_final=len(moov)
    new_mdat_start=len(ftyp)+len(free)+moov_size_final+8
    first_video_rel=first_off-mdat_data_start; pad_abs=new_mdat_start+len(new_mdat_content)-PADDING_SIZE
    new_v_offsets=[]
    for off in video_chunks:
        rel=off-mdat_data_start
        new_v_offsets.append(new_mdat_start+rel if rel<=first_video_rel else new_mdat_start+rel-sei_removed)
    new_v_offsets.extend([pad_abs]*pad_count)
    new_a_offsets=[]
    if has_audio:
        for off in audio_chunks:
            rel=off-mdat_data_start
            new_a_offsets.append(new_mdat_start+rel if rel<first_video_rel else new_mdat_start+rel-sei_removed)
    v_stbl_parts[-1]=build_stco(new_v_offsets)
    video_stbl=build_box('stbl',b''.join(v_stbl_parts)); video_minf=build_box('minf',video_vmhd+video_dinf+video_stbl)
    video_mdia=build_box('mdia',video_mdhd+video_hdlr+video_minf); video_trak=build_box('trak',video_tkhd+video_edts+video_mdia)
    if has_audio:
        audio_stbl=build_box('stbl',audio_stsd+audio_stts_new+audio_stsc+audio_stsz+build_stco(new_a_offsets)+a_sgpd+a_sbgp)
        audio_minf=build_box('minf',audio_smhd+audio_dinf+audio_stbl); audio_mdia=build_box('mdia',audio_mdhd+audio_hdlr+audio_minf)
        audio_trak=build_box('trak',audio_tkhd+audio_edts+audio_mdia)
    moov=build_box('moov',mvhd+video_trak+audio_trak+udta)
    if len(moov)!=moov_size_final: raise ValueError('Ukuran metadata berubah saat membangun ulang MP4.')
    output=ftyp+free+moov+new_mdat
    with open(output_path,'wb') as f: f.write(output)
    return {'input_size':len(data),'output_size':len(output),'size_delta':len(output)-len(data),'original_frames':orig_frames,'declared_frames':total_frames,'ghost_frames':pad_count,'multiplier':multiplier}
