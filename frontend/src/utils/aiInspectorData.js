export function buildInspectorDataFromLog(log) {
  if (log.analysis) {
    return {
      ...log.analysis,
      mssv: log.analysis.mssv || log.mssv,
      student_name: log.analysis.student_name || log.student_name,
      session_code: log.analysis.session_code || log.session_code,
      device_code: log.analysis.device_code || log.device_code,
      transaction_id: log.transaction_id || log.analysis.transaction_id,
      attempt: log.attempt_number || log.analysis.attempt || 1,
      result_code: log.result_code || log.analysis.result_code,
      score: log.verification_score ?? log.analysis.score,
      processing_time_ms: log.processing_time_ms ?? log.analysis.processing_time_ms,
      failure_reason: log.failure_reason ?? log.analysis.failure_reason,
      captured_at: log.analysis.captured_at || log.created_at,
    };
  }
  return {
    mssv: log.mssv,
    student_name: log.student_name,
    session_code: log.session_code,
    device_code: log.device_code,
    transaction_id: log.transaction_id,
    attempt: log.attempt_number || 1,
    max_attempts: 3,
    result_code: log.result_code,
    score: log.verification_score,
    processing_time_ms: log.processing_time_ms,
    failure_reason: log.failure_reason,
    captured_at: log.created_at,
    reference_image_url: log.has_reference_image && log.student_id
      ? `/api/v1/students/${log.student_id}/face-profile/image`
      : null,
    pipeline_steps: [],
  };
}
