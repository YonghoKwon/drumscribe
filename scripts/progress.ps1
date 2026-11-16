param([int]$Step = 1, [int]$Percent = 0, [string]$Note = '', [string]$Immediate = '')
$clock = Get-Date
$names = @('저장소 초기화','환경·실행성 검증','드럼 전용 채보','양자화·기보','밴드 음원','서버·프런트','문서·자체 점검')
$minutes = @(10,50,60,50,40,70,30)
$rows = @()
if ($Immediate) { $rows += "즉시 보고: $Immediate`n" }
$rows += $clock.ToString('yyyy-MM-dd HH:mm') + ' KST | 작업명: ROUND-01 | 모델: gpt-6.1-sol high | 다음 보고 시각: ' + $clock.AddHours(1).ToString('HH:mm') + ' KST'
$rows += ''
$rows += '| 단계 | 상태 | 진행률 | 예상 완료 시각(KST) | 비고 |'
$rows += '|---|---|---:|---|---|'
$done = if ($Step -gt 0) { '0~' + ($Step - 1) } else { '없음' }
$rows += "| 완료 단계 통합 ($done) | 완료 | 100% | $($clock.ToString('HH:mm')) | 선행 단계 완료. 상세 증거는 커밋 및 결과 파일 참조. |"
$eta = $clock
for ($i=$Step; $i -le 6; $i++) {
    $status = if ($i -eq $Step) { '진행' } else { '대기' }
    $pc = if ($i -eq $Step) { $Percent } else { 0 }
    $eta = $eta.AddMinutes($minutes[$i] * (1-$pc/100))
    $memo = if ($i -eq $Step) { $Note } else { '선행 단계 의존' }
    $rows += "| $i $($names[$i]) | $status | $pc% | $($eta.ToString('HH:mm')) | $memo |"
}
$block = if ($Immediate) { $Immediate } else { '없음' }
$rows += "| 차단/결정 필요 | 보고 | 해당 없음 | 해당 없음 | $block |"
$total = [math]::Round(100*($Step+$Percent/100)/7)
$rows += "| 전체 | 진행 | $total% (완료 $Step/7) | $($eta.ToString('HH:mm')) | 7단계 리뷰·PR·머지 실행 안 함. |"
[IO.File]::WriteAllLines((Join-Path $PSScriptRoot '../docs/ai/progress/ROUND-01.md'), $rows, [Text.UTF8Encoding]::new($false))
