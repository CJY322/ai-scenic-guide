param()

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing.Common

$repoRoot = Split-Path -Parent $PSScriptRoot
$evidencePath = Join-Path $repoRoot 'services\api-server\outputs\experiment8\e2e_results.json'
$outputRoot = Join-Path $PSScriptRoot '实验8截图'
New-Item -ItemType Directory -Force -Path $outputRoot | Out-Null
$evidence = Get-Content -Raw -Encoding UTF8 -LiteralPath $evidencePath | ConvertFrom-Json

function Font([float]$size, [bool]$bold = $false) {
    $style = if ($bold) { [System.Drawing.FontStyle]::Bold } else { [System.Drawing.FontStyle]::Regular }
    return [System.Drawing.Font]::new('Microsoft YaHei', $size, $style, [System.Drawing.GraphicsUnit]::Pixel)
}
function Brush([string]$color) { [System.Drawing.SolidBrush]::new([System.Drawing.ColorTranslator]::FromHtml($color)) }
function Pen([string]$color, [float]$width = 2) { [System.Drawing.Pen]::new([System.Drawing.ColorTranslator]::FromHtml($color), $width) }
function Text($g,[string]$value,[float]$x,[float]$y,[float]$size,[string]$color,[bool]$bold=$false) {
    $f=Font $size $bold; $b=Brush $color; $g.DrawString($value,$f,$b,$x,$y); $b.Dispose(); $f.Dispose()
}
function Canvas([int]$w,[int]$h) {
    $bmp=[System.Drawing.Bitmap]::new($w,$h); $g=[System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode=[System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
    $g.TextRenderingHint=[System.Drawing.Text.TextRenderingHint]::AntiAliasGridFit
    $g.Clear([System.Drawing.ColorTranslator]::FromHtml('#f5f8fc'))
    @{Bitmap=$bmp;Graphics=$g}
}
function Box($g,[int]$x,[int]$y,[int]$w,[int]$h,[string]$fill,[string]$label) {
    $b=Brush $fill; $p=Pen '#9fb3c8' 2; $g.FillRectangle($b,$x,$y,$w,$h); $g.DrawRectangle($p,$x,$y,$w,$h); $b.Dispose(); $p.Dispose()
    Text $g $label ($x+18) ($y+18) 23 '#17324d' $true
}
function Arrow($g,[int]$x1,[int]$y1,[int]$x2,[int]$y2,[string]$label) {
    $p=Pen '#356e86' 3; $p.CustomEndCap=[System.Drawing.Drawing2D.AdjustableArrowCap]::new(5,7); $g.DrawLine($p,$x1,$y1,$x2,$y2); $p.Dispose()
    Text $g $label ([math]::Min($x1,$x2)+20) ($y1-32) 17 '#405566'
}
function Save($canvas,[string]$name) {
    $canvas.Bitmap.Save((Join-Path $outputRoot $name),[System.Drawing.Imaging.ImageFormat]::Png)
    $canvas.Graphics.Dispose(); $canvas.Bitmap.Dispose()
}

# 图3-1：系统集成顺序与信任边界
$c=Canvas 1800 900; $g=$c.Graphics
Text $g '图3-1  AI能力与软件系统集成调用顺序' 55 35 40 '#17324d' $true
$actors=@(@(70,'游客'),@(350,'Vue游客端'),@(690,'FastAPI业务层'),@(1040,'Dify云端'),@(1360,'灵山知识库'),@(1580,'分析日志'))
foreach($actor in $actors){Box $g $actor[0] 125 190 75 '#e8f2ff' $actor[1]; $p=Pen '#b9c7d5' 2; $g.DrawLine($p,$actor[0]+95,200,$actor[0]+95,820); $p.Dispose()}
Arrow $g 165 260 445 260 '① 输入问题/兴趣'
Arrow $g 445 330 785 330 '② POST /chat + session_id'
Arrow $g 785 400 1135 400 '③ 外部AI调用（等待）'
Arrow $g 1135 470 1455 470 '④ 检索景区资料'
Arrow $g 1455 540 1135 540 '⑤ 返回检索上下文'
Arrow $g 1135 610 785 610 '⑥ 回答、来源、用量'
Arrow $g 785 680 1675 680 '⑦ request_id写入分析日志'
Arrow $g 785 750 445 750 '⑧ answer/sources/latency'
Arrow $g 445 810 165 810 '⑨ 展示、修改/重试/放弃'
$tb=Brush '#fff7ed'; $g.FillRectangle($tb,620,210,16,610); $tb.Dispose(); Text $g '信任边界：浏览器输入进入后端' 590 840 18 '#9a3412'
$tb=Brush '#fdecec'; $g.FillRectangle($tb,980,210,16,610); $tb.Dispose(); Text $g '外部边界：后端将必要上下文发送给Dify' 975 870 18 '#9a3412'
Save $c '图3-1-系统集成顺序图.png'

# 图3-10：状态机
$c=Canvas 1500 720; $g=$c.Graphics
Text $g '图3-10  前端任务状态与恢复规则' 55 35 40 '#17324d' $true
$states=@(@(80,270,'等待输入','#e8f2ff'),@(360,270,'处理中','#fff3d8'),@(680,120,'成功','#eaf7ee'),@(680,270,'失败','#fdecec'),@(680,420,'已取消','#f5eafe'))
foreach($s in $states){Box $g $s[0] $s[1] 200 85 $s[3] $s[2]}
Arrow $g 280 312 360 312 '发送'
Arrow $g 560 295 680 160 '返回并校验'
Arrow $g 560 312 680 312 '超时/网络/拒绝'
Arrow $g 560 330 680 462 '用户取消/刷新'
Arrow $g 880 312 1120 312 '重新发送'
Arrow $g 880 462 1120 462 '确认后重试'
Box $g 1120 255 270 120 '#ffffff' '新任务（新request_id）'
Box $g 1120 405 270 120 '#ffffff' '迟到结果丢弃'
Text $g '会话ID和最近30条消息保存在localStorage中24小时；loading状态刷新后恢复为“已取消”，不伪造任务继续执行。' 100 620 22 '#405566'
Save $c '图3-10-任务状态机.png'

# 图3-11：端到端测试表
$c=Canvas 1600 1040; $g=$c.Graphics
Text $g '图3-11  11条端到端测试实测结果' 55 35 40 '#17324d' $true
$headers=@(@(70,'编号'),@(180,'用例'),@(770,'实际'),@(970,'耗时/ms'),@(1210,'结果'))
$hb=Brush '#1d4ed8'; $g.FillRectangle($hb,55,120,1490,70); $hb.Dispose()
foreach($h in $headers){Text $g $h[1] $h[0] 142 22 '#ffffff' $true}
for($i=0;$i -lt $evidence.cases.Count;$i++){
    $item=$evidence.cases[$i]; $y=205+$i*68
    if($i%2 -eq 1){$b=Brush '#eff6ff';$g.FillRectangle($b,55,$y-5,1490,58);$b.Dispose()}
    Text $g $item.id 70 ($y+7) 20 '#244052'
    Text $g $item.name 180 ($y+7) 20 '#244052'
    Text $g $item.actual 770 ($y+7) 20 '#244052'
    Text $g ([string]$item.elapsed_ms) 970 ($y+7) 20 '#244052'
    Text $g $(if($item.passed){'PASS'}else{'FAIL'}) 1210 ($y+7) 20 $(if($item.passed){'#14715f'}else{'#b91c1c'}) $true
}
Text $g ('汇总：{0}/{1}通过；正常服务8000，故障注入服务8001。' -f $evidence.summary.passed,$evidence.summary.total) 480 980 22 '#405566'
Save $c '图3-11-端到端测试结果.png'

Get-ChildItem -File -LiteralPath $outputRoot | Select-Object Name,Length
