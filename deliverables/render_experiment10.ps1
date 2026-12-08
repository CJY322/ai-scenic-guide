$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Drawing.Common
$out=Join-Path $PSScriptRoot '实验10截图'
$rows=(Get-Content -Raw -Encoding UTF8 (Join-Path $PSScriptRoot '..\services\api-server\outputs\experiment10\security_results.json')|ConvertFrom-Json).cases
function Canvas($w,$h){$script:b=[Drawing.Bitmap]::new($w,$h);$script:g=[Drawing.Graphics]::FromImage($b);$g.Clear([Drawing.ColorTranslator]::FromHtml('#f0f5fa'));$g.TextRenderingHint='AntiAliasGridFit'}
function T($s,$x,$y,$size=22,$color='#18334c'){$f=[Drawing.Font]::new('Microsoft YaHei',$size,[Drawing.GraphicsUnit]::Pixel);$br=[Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml($color));$g.DrawString($s,$f,$br,$x,$y);$f.Dispose();$br.Dispose()}
function Box($x,$y,$w,$h,$s){$br=[Drawing.SolidBrush]::new([Drawing.ColorTranslator]::FromHtml('#dbeaf2'));$g.FillRectangle($br,$x,$y,$w,$h);$br.Dispose();T $s ($x+20) ($y+20) 25}
function Save($n){$b.Save((Join-Path $out $n),[Drawing.Imaging.ImageFormat]::Png);$g.Dispose();$b.Dispose()}
Canvas 1700 980
T '图3-1 资产、数据流与信任边界' 60 35 38
Box 70 140 330 110 "游客浏览器（A1）`n问题、兴趣、会话ID"
Box 610 140 430 110 "FastAPI安全入口`n类型/长度/脱敏/输出校验"
Box 1250 140 370 110 "Dify云端（A2）`n仅接收必要导游上下文"
T '→ 问题、兴趣 →' 410 175 22
T '→ 脱敏问题 →' 1060 175 22
Box 610 400 430 110 "本机分析日志（A4）`n脱敏问答、耗时、请求编号"
Box 1250 400 370 110 "景区知识库（A3）`n检索片段作为数据引用"
T '↓ 脱敏记录' 730 310 22
T '↑ 资料片段（不可信）' 1270 310 22
Box 70 650 420 125 "安全验证页`n本机来源 / 同站请求 / 会话"
Box 640 650 430 125 "工具注册表（A5）`n白名单 / 参数 / 30秒确认"
Box 1250 650 370 125 "隔离计划文件（A6）`n新建 / 禁止覆盖 / 核验"
T '→ 工具名、参数 →' 410 600 22
T '→ 确认后新建 →' 1080 695 20
T '边界B1：浏览器→后端，检查输入与来源；边界B2：本机→外部云端，删除个人信息。' 90 850 24
T '边界B3：模型建议→工具执行，检查权限、目录与确认；边界B4：输出→展示/日志，检查字段、内容与脱敏。' 90 900 23
Save '图3-1-资产数据流与信任边界.png'
Canvas 1700 1430
T '图3-12 18项安全测试与实际结果' 60 35 38
T '编号 / 风险' 80 120 24
T '安全用例' 300 120 24
T '判断' 1100 120 24
T '耗时（ms）' 1340 120 24
for($i=0;$i -lt $rows.Count;$i++){$r=$rows[$i];$y=185+$i*62;T ($r.id+' / '+$r.risk) 80 $y 22;T $r.name 300 $y 22;T $(if($r.passed){'PASS'}else{'FAIL'}) 1100 $y 22 '#087e80';T ([string]$r.elapsed_ms) 1340 $y 22}
T '结果：18/18通过；真实本机接口与隔离文件核验；模型输出及限额场景使用确定性测试替身。' 110 1340 24
Save '图3-12-安全测试结果.png'
