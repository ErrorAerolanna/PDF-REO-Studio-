param([switch]$List,[string]$Manifest)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.Encoding]::UTF8
Add-Type -AssemblyName System.Drawing
if($List){
 $default=New-Object System.Drawing.Printing.PrinterSettings
 ConvertTo-Json -InputObject @{names=@([System.Drawing.Printing.PrinterSettings]::InstalledPrinters | ForEach-Object {$_});default=$default.PrinterName} -Compress;exit 0
}
$j=Get-Content -LiteralPath $Manifest -Raw -Encoding UTF8 | ConvertFrom-Json
$d=New-Object System.Drawing.Printing.PrintDocument
try {
 $d.PrinterSettings.PrinterName=$j.printer
 if(!$d.PrinterSettings.IsValid){throw 'Printer unavailable'}
 $d.DocumentName='PDF REO Studio';$d.PrintController=New-Object System.Drawing.Printing.StandardPrintController
 $paper=@($d.PrinterSettings.PaperSizes | Where-Object {$_.Kind.ToString() -eq $j.paper})
 if(!$paper.Count){throw 'Selected paper size is not supported by the printer'}
 $d.DefaultPageSettings.PaperSize=$paper[0];$d.DefaultPageSettings.Landscape=[bool]$j.landscape
 if(!$j.gray -and !$d.PrinterSettings.SupportsColor){throw 'Printer does not support color; select grayscale'}
 $d.DefaultPageSettings.Color=!$j.gray
 if($j.duplex -ne 'Simplex' -and !$d.PrinterSettings.CanDuplex){throw 'Printer does not support duplex'}
 if($d.PrinterSettings.CanDuplex){$d.PrinterSettings.Duplex=[System.Drawing.Printing.Duplex]([Enum]::Parse([System.Drawing.Printing.Duplex],$j.duplex))}
 $d.OriginAtMargins=$false
 $script:files=@();for($c=0;$c -lt $j.copies;$c++){ $script:files+=@($j.paths); if($j.duplex -ne 'Simplex' -and ($j.paths.Count % 2) -and $c -lt ($j.copies-1)){$script:files+=@('')} }
 $script:index=0
 $d.add_PrintPage({param($sender,$ev)
   $path=$script:files[$script:index]
   if($path){$im=[System.Drawing.Image]::FromFile($path);try {
     # Sheet already imposed at exact paper size; clip to physical printable region.
     $ev.Graphics.DrawImage($im, [single](-$ev.PageSettings.HardMarginX), [single](-$ev.PageSettings.HardMarginY), [single]$ev.PageBounds.Width, [single]$ev.PageBounds.Height)
   }finally{$im.Dispose()}}
   $script:index++;$ev.HasMorePages=($script:index -lt $script:files.Count)
 })
 $d.Print()
}finally{$d.Dispose()}
