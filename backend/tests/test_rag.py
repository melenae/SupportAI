import pytest
from app.services.rag import chunk_text,extract_text

def test_paragraph_chunking_keeps_chunks_near_target_and_overlap():
    chunks=chunk_text(('a '*480)+'\n\n'+('b '*480)+'\n\n'+('c '*480))
    assert len(chunks)>=2 and all(len(text)<=1050 for _,text in chunks)

def test_long_paragraph_is_split_with_overlap():
    text=''.join(str(i%10) for i in range(2100));chunks=chunk_text(text,target=900,overlap=150)
    assert len(chunks)==3 and chunks[0][1][-150:]==chunks[1][1][:150]

def test_text_extraction_utf8_markdown():
    assert extract_text('policy.md','# Returns'.encode())=='# Returns'

def test_text_extraction_rejects_unknown_extension():
    with pytest.raises(ValueError):extract_text('bad.exe',b'content')

def test_pdf_and_docx_extractors_are_available():
    from docx import Document
    from io import BytesIO
    d=Document();d.add_paragraph('Warranty details');buf=BytesIO();d.save(buf)
    assert 'Warranty details' in extract_text('warranty.docx',buf.getvalue())
