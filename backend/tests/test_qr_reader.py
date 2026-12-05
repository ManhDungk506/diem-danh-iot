import pytest
from app.services.qr_service import QRService

def test_valid_qr_mssv():
    raw_qr = "  22123456 \n"
    is_valid, cleaned, err = QRService.clean_and_validate_mssv(raw_qr)
    assert is_valid is True
    assert cleaned == "22123456"
    assert err is None

def test_qr_with_url():
    raw_qr = "https://example.com/checkin?id=22123456"
    is_valid, cleaned, err = QRService.clean_and_validate_mssv(raw_qr)
    assert is_valid is False
    assert "URL" in err

def test_empty_qr():
    raw_qr = "   "
    is_valid, cleaned, err = QRService.clean_and_validate_mssv(raw_qr)
    assert is_valid is False

def test_qr_special_characters():
    raw_qr = "22123456@!#$"
    is_valid, cleaned, err = QRService.clean_and_validate_mssv(raw_qr)
    assert is_valid is False
    assert "đặc biệt" in err
