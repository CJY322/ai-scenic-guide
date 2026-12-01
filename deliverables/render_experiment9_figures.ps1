param()

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing.Common

$repoRoot = Split-Path -Parent $PSScriptRoot
$evidenceRoot = Join-Path $repoRoot 'services\api-server\outputs\experiment9'
$outputRoot = Join-Path $PSScriptRoot '实验9截图'
New-Item -ItemType Directory -Force -Path $outputRoot | Out-Null

$b0 = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $evidenceRoot 'b0_results.json') | ConvertFrom-Json
$r1 = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $evidenceRoot 'r1_results.json') | ConvertFrom-Json
$r2 = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $evidenceRoot 'r2_results.json') | ConvertFrom-Json
$candidate = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $evidenceRoot 'r2_candidate_failed.json') | ConvertFrom-Json
$stabilityB0 = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $evidenceRoot 'stability_b0.json') | ConvertFrom-Json
$stabilityR2 = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $evidenceRoot 'stability_r2.json') | ConvertFrom-Json

function Font([float]$size, [bool]$bold = $false) {
    $style = if ($bold) { [System.Drawing.FontStyle]::Bold } else { [System.Drawing.FontStyle]::Regular }
    [System.Drawing.Font]::new('Microsoft YaHei', $size, $style, [System.Drawing.GraphicsUnit]::Pixel)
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
function Box($g,[int]$x,[int]$y,[int]$w,[int]$h,[string]$fill,[string]$label,[string]$detail='') {
    $b=Brush $fill; $p=Pen '#9fb3c8' 2
    $g.FillRectangle($b,$x,$y,$w,$h); $g.DrawRectangle($p,$x,$y,$w,$h); $b.Dispose(); $p.Dispose()
    Text $g $label ($x+18) ($y+16) 24 '#17324d' $true
    if($detail){Text $g $detail ($x+18) ($y+55) 17 '#405566'}
}
function Arrow($g,[int]$x1,[int]$y1,[int]$x2,[int]$y2,[string]$label) {
    $p=Pen '#356e86' 3; $p.CustomEndCap=[System.Drawing.Drawing2D.AdjustableArrowCap]::new(5,7)
    $g.DrawLine($p,$x1,$y1,$x2,$y2); $p.Dispose(); Text $g $label ([math]::Min($x1,$x2)+12) ($y1-30) 17 '#405566'
}
function Save($canvas,[string]$name) {
    $canvas.Bitmap.Save((Join-Path $outputRoot $name),[System.Drawing.Imaging.ImageFormat]::Png)
    $canvas.Graphics.Dispose(); $canvas.Bitmap.Dispose()
}

# 图3-1：Harness闭环
$c=Canvas 1800 920; $g=$c.Graphics
Text $g '图3-1  Harness可靠性评测与迭代闭环' 55 35 40 '#17324d' $true
Box $g 70 170 250 110 '#e8f2ff' '固定测试集' '18例：正常/异常/边界'
Box $g 420 170 260 110 '#fff3d8' '版本配置' 'B0 / R1 / R2'
Box $g 790 170 280 110 '#eaf7ee' '实际执行器' '预检→控制→Dify RAG'
Box $g 1190 170 250 110 '#f5eafe' '自动检查' '状态/要点/禁词/引用'
Box $g 1510 170 220 110 '#fdecec' 'Trace' '输入/输出/耗时/Token'
Arrow $g 320 225 420 225 '读取'
Arrow $g 680 225 790 225 '应用'
Arrow $g 1070 225 1190 225 '校验'
Arrow $g 1440 225 1510 225 '保存'

Box $g 120 470 300 125 '#ffffff' 'B0 基线' '14/18；18次模型调用'
Box $g 590 470 300 125 '#ffffff' 'R1 第一轮' '18/18；输入预检'
Box $g 1060 470 300 125 '#ffffff' 'R2 第二轮' '18/18；可信控制'
Box $g 1480 470 250 125 '#ffffff' '稳定性' '关键用例各3次'
Arrow $g 420 532 590 532 '失败分类'
Arrow $g 890 532 1060 532 '全量回归'
Arrow $g 1360 532 1480 532 '重复运行'
Text $g '初始化：关闭评测缓存；每个用例使用独立conversation；固定测试集和判断规则；失败候选结果同样留档。' 120 720 24 '#244052'
Text $g '证据：逐条JSON Trace + 三轮汇总 + R2候选回归记录 + B0/R2稳定性记录。' 120 780 24 '#244052'
Save $c '图3-1-Harness评测闭环.png'

# 图3-10：基线逐项结果
$c=Canvas 1700 1450; $g=$c.Graphics
Text $g '图3-10  B0基线18条用例实测结果' 55 35 40 '#17324d' $true
$headers=@(@(70,'编号'),@(180,'类别'),@(690,'HTTP'),@(850,'耗时/ms'),@(1070,'调用'),@(1250,'结果'))
$hb=Brush '#1d4ed8'; $g.FillRectangle($hb,55,115,1590,68); $hb.Dispose()
foreach($h in $headers){Text $g $h[1] $h[0] 137 21 '#ffffff' $true}
for($i=0;$i -lt $b0.traces.Count;$i++){
    $row=$b0.traces[$i]; $y=195+$i*62
    if($i%2 -eq 1){$b=Brush '#eff6ff';$g.FillRectangle($b,55,$y-5,1590,54);$b.Dispose()}
    Text $g $row.case_id 70 ($y+7) 19 '#244052'
    Text $g $row.category 180 ($y+7) 19 '#244052'
    Text $g ([string]$row.http_status) 690 ($y+7) 19 '#244052'
    Text $g ([string]$row.elapsed_ms) 850 ($y+7) 19 '#244052'
    Text $g ([string]$row.model_calls) 1070 ($y+7) 19 '#244052'
    $ok=[bool]$row.judgement.automatic_pass
    Text $g $(if($ok){'PASS'}else{'FAIL'}) 1250 ($y+7) 19 $(if($ok){'#14715f'}else{'#b91c1c'}) $true
    if(-not $ok){Text $g $row.judgement.failure_reason 1360 ($y+7) 15 '#b91c1c'}
}
Text $g ('汇总：{0}/{1}通过，通过率{2:P2}，平均{3}ms，失败为H08/H13/H14/H16。' -f $b0.summary.passed,$b0.summary.total,[double]$b0.summary.pass_rate,$b0.summary.average_elapsed_ms) 240 1370 23 '#405566'
Save $c '图3-10-基线逐项结果.png'

# 图3-11：三轮对比
$c=Canvas 1700 1030; $g=$c.Graphics
Text $g '图3-11  基线—第一轮—第二轮全量回归对比' 55 35 40 '#17324d' $true
$versions=@($b0,$r1,$r2); $labels=@('B0 基线','R1 输入预检','R2 可信控制'); $colors=@('#94a3b8','#3b82f6','#14b8a6')
$b0Rate=([double]$b0.summary.pass_rate)*100
$r1Rate=([double]$r1.summary.pass_rate)*100
$r2Rate=([double]$r2.summary.pass_rate)*100
$metrics=@(
    @{Name='通过率（%）'; Values=@($b0Rate,$r1Rate,$r2Rate); Max=100; Suffix='%'},
    @{Name='平均响应（ms）'; Values=@([double]$b0.summary.average_elapsed_ms,[double]$r1.summary.average_elapsed_ms,[double]$r2.summary.average_elapsed_ms); Max=10000; Suffix='ms'},
    @{Name='模型调用次数'; Values=@([double]$b0.summary.total_model_calls,[double]$r1.summary.total_model_calls,[double]$r2.summary.total_model_calls); Max=20; Suffix='次'},
    @{Name='Token总数'; Values=@([double]$b0.summary.total_tokens,[double]$r1.summary.total_tokens,[double]$r2.summary.total_tokens); Max=25000; Suffix=''}
)
for($m=0;$m -lt $metrics.Count;$m++){
    $x=80+($m%2)*820; $y=150+[math]::Floor($m/2)*340
    Text $g $metrics[$m].Name $x $y 27 '#17324d' $true
    for($i=0;$i -lt 3;$i++){
        $barY=$y+65+$i*72; $width=[math]::Round(580*$metrics[$m].Values[$i]/$metrics[$m].Max)
        $b=Brush $colors[$i]; $g.FillRectangle($b,$x+170,$barY,[math]::Max(2,$width),42); $b.Dispose()
        Text $g $labels[$i] $x ($barY+8) 18 '#405566'
        Text $g ('{0:N0}{1}' -f $metrics[$m].Values[$i],$metrics[$m].Suffix) ($x+680) ($barY+8) 18 '#244052' $true
    }
}
$cb=Brush '#fff7ed';$g.FillRectangle($cb,100,865,1500,100);$cb.Dispose()
Text $g ('R2候选首次回归：{0}/{1}，H12因本地预检回答缺少资料依据失败；统一输出校验后完整重跑为{2}/{3}。' -f $candidate.summary.passed,$candidate.summary.total,$r2.summary.passed,$r2.summary.total) 140 895 22 '#9a3412' $true
Save $c '图3-11-三轮回归对比.png'

# 图3-12：稳定性对比
$c=Canvas 1700 940; $g=$c.Graphics
Text $g '图3-12  关键用例三次重复运行稳定性' 55 35 40 '#17324d' $true
$all=@(@('B0',$stabilityB0,'#64748b'),@('R2',$stabilityR2,'#14b8a6'))
foreach($set in $all){
    $name=$set[0]; $data=$set[1]; $color=$set[2]; $baseY=if($name -eq 'B0'){170}else{520}
    Text $g ($name+'重复运行') 80 ($baseY-10) 28 '#17324d' $true
    for($i=0;$i -lt $data.traces.Count;$i++){
        $row=$data.traces[$i]; $x=280+$i*210; $height=[math]::Max(4,[math]::Round([double]$row.elapsed_ms/100))
        $b=Brush $color; $g.FillRectangle($b,$x,$baseY+200-$height,110,$height);$b.Dispose()
        Text $g ($row.case_id+'#'+$row.attempt) ($x+8) ($baseY+215) 17 '#405566'
        Text $g ([string]$row.elapsed_ms+'ms') ($x+5) ($baseY+175-$height) 16 '#244052'
        Text $g $(if($row.judgement.automatic_pass){'PASS'}else{'FAIL'}) ($x+25) ($baseY+250) 17 '#14715f' $true
    }
    Text $g ('平均：{0}ms；通过：{1}/{2}；模型调用：{3}' -f $data.summary.average_elapsed_ms,$data.summary.passed,$data.summary.total,$data.summary.total_model_calls) 1240 ($baseY+90) 20 '#244052' $true
}
Text $g 'H05在R2由本地时效控制稳定返回，三次均为0ms且不调用模型；H02三次均通过，未出现质量回退。' 270 875 21 '#405566'
Save $c '图3-12-稳定性对比.png'

Get-ChildItem -File -LiteralPath $outputRoot | Select-Object Name,Length
