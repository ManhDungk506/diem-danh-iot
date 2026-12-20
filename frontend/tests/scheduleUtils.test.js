import assert from 'node:assert/strict';
import test from 'node:test';
import { addDays, courseWeeks } from '../src/services/scheduleUtils.js';

test('chọn hai ngày bất kỳ qua năm mới và xếp lịch vào thứ Tư', () => {
  const weeks = courseWeeks('2026-12-31', '2027-01-10');
  assert.deepEqual(weeks, { firstWeek: '2026-12-28', lastWeek: '2027-01-04' });
  assert.equal(addDays(weeks.firstWeek, 2), '2026-12-30');
  assert.equal(addDays(weeks.lastWeek, 2), '2027-01-06');
});

test('hai ngày trong cùng tuần tạo một buổi dù chọn Chủ nhật rồi thứ Hai', () => {
  assert.deepEqual(courseWeeks('2026-12-20', '2026-12-14'), {
    firstWeek: '2026-12-14', lastWeek: '2026-12-14',
  });
});

test('cho phép xóa từng ô để nhập lại và báo lỗi khi tuần cuối đứng trước tuần đầu', () => {
  assert.equal(courseWeeks('', '2026-12-15'), null);
  assert.equal(courseWeeks('2026-12-15', ''), null);
  assert.ok(courseWeeks('2026-12-21', '2026-12-20').error);
});

test('giới hạn 52 tuần tính theo thứ Hai như API', () => {
  assert.equal(courseWeeks('2026-01-05', '2027-01-10').lastWeek, '2027-01-04');
  assert.ok(courseWeeks('2026-01-05', '2027-01-11').error);
});
