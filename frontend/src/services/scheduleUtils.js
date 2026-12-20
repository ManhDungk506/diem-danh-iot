export const days = ['Thứ Hai', 'Thứ Ba', 'Thứ Tư', 'Thứ Năm', 'Thứ Sáu', 'Thứ Bảy', 'Chủ nhật'];

export function today() {
  return new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Ho_Chi_Minh' }).format(new Date());
}

export function addDays(date, count) {
  const value = new Date(date);
  value.setUTCDate(value.getUTCDate() + count);
  return value.toISOString().slice(0, 10);
}

export function monday(date) {
  return addDays(date, -((new Date(date).getUTCDay() + 6) % 7));
}

// Giữ nguyên ngày trong ô nhập. Lịch học dùng thứ Hai làm mốc cho mỗi tuần.
export function courseWeeks(firstDate, lastDate) {
  if (!firstDate || !lastDate) return null;
  const firstWeek = monday(firstDate);
  const lastWeek = monday(lastDate);
  if (lastWeek < firstWeek) return { error: 'Tuần cuối không được trước tuần đầu.' };
  if (lastWeek > addDays(firstWeek, 52 * 7)) return { error: 'Tuần cuối chỉ được cách tuần đầu tối đa 52 tuần.' };
  return { firstWeek, lastWeek };
}

export function formatDate(date) {
  return date.slice(0, 10).split('-').reverse().join('/');
}

export function semesterNow() {
  const [year, month] = today().split('-').map(Number);
  return month >= 8 ? year + '-1' : (year - 1) + (month < 6 ? '-2' : '-3');
}

export function semesterLabel(value) {
  const [year, term] = value.split('-');
  return 'HK ' + term + ' · ' + year + '–' + (Number(year) + 1);
}

export function errorText(err) {
  const detail = err.response?.data?.detail;
  if (Array.isArray(detail)) return detail.map(d => d.msg.replace('Value error, ', '')).join(' ');
  return detail?.message || detail || 'Không thể kết nối máy chủ. Vui lòng thử lại.';
}
