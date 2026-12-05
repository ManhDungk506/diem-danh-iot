from typing import Dict, Any
from app.schemas.attendance import DeviceSimulatorState

class LCDSimulator:
    """Bộ tạo nội dung màn hình LCD 16x2 / 20x4 và trạng thái LED/Buzzer."""
    
    @staticmethod
    def render_state(
        mssv: str,
        student_name: str,
        result_code: str,
        failure_reason: str = None
    ) -> DeviceSimulatorState:
        """
        Sinh trạng thái hiển thị chuẩn cho LCD, LED và Buzzer dựa trên kết quả nghiệp vụ backend.
        """
        clean_name = (student_name[:18] + '..') if student_name and len(student_name) > 20 else (student_name or "N/A")
        
        if result_code == "MATCH":
            return DeviceSimulatorState(
                lcd_line1="-- DIEM DANH OK --",
                lcd_line2=f"MSSV: {mssv}",
                lcd_line3=f"SV: {clean_name}",
                lcd_line4="CHUC BUOI HOC TOT!",
                led_color="green",
                buzzer_action="short_beep"
            )
        elif result_code == "ALREADY_ATTENDED":
            return DeviceSimulatorState(
                lcd_line1="-- DA DIEM DANH --",
                lcd_line2=f"MSSV: {mssv}",
                lcd_line3=f"SV: {clean_name}",
                lcd_line4="TRUNG BAN GHI",
                led_color="yellow",
                buzzer_action="error_beep"
            )
        else:
            # Các trường hợp lỗi: NO_MATCH, UNCERTAIN, NO_FACE, MULTIPLE_FACES, LOW_QUALITY, NOT_IN_CLASS, SESSION_CLOSED...
            short_reason = result_code.replace("_", " ")[:20]
            return DeviceSimulatorState(
                lcd_line1="-- THAT BAI --",
                lcd_line2=f"MSSV: {mssv}",
                lcd_line3=f"LOI: {short_reason}",
                lcd_line4="VUI LONG THU LAI",
                led_color="red",
                buzzer_action="error_beep"
            )
