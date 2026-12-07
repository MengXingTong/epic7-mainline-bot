using System;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Security.Cryptography;
using System.Diagnostics;
using System.Windows.Forms;
using System.Threading;
[assembly: AssemblyTitle("第七史诗 · 行动控制台")]
[assembly: AssemblyProduct("Epic Seven Assistant")]
class Launcher {
 static string Hex(byte[] data){return BitConverter.ToString(data).Replace("-","").ToLowerInvariant();}
 [STAThread] static int Main(string[] args){
  try {
   bool check=args.Length==1 && args[0]=="--self-check";
   if(args.Length>0 && !check)throw new Exception("支持的参数：--self-check（离线自检）。");
   string here=Path.GetDirectoryName(Application.ExecutablePath);
   if(String.Equals(Path.GetPathRoot(here),@"C:\",StringComparison.OrdinalIgnoreCase)){
    if(!Directory.Exists(@"E:\"))throw new Exception("请将 EXE 移到非 C 盘后再次双击，以便保存运行库与记录。");
    here=@"E:\Epic7-Assistant";
   }
   string version=Assembly.GetExecutingAssembly().GetName().Version.ToString(3);
   string home=Path.Combine(here,"Epic7-Data"), pack=Path.Combine(here,"Epic7-Runtime-"+version),tmp=Path.Combine(home,"temp");
   Directory.CreateDirectory(tmp);
   Environment.SetEnvironmentVariable("TEMP",tmp);Environment.SetEnvironmentVariable("TMP",tmp);
   Environment.SetEnvironmentVariable("TMPDIR",tmp);Environment.SetEnvironmentVariable("PYTHONDONTWRITEBYTECODE","1");
   Environment.SetEnvironmentVariable("EPIC7_ASSISTANT_HOME",Path.Combine(home,"assistant"));
   using(var gate=new Mutex(false,@"Local\Epic7-Assistant-"+version+"-extract")){
    bool entered=false;try{
     try{entered=gate.WaitOne(TimeSpan.FromMinutes(3));}catch(AbandonedMutexException){entered=true;}
     if(!entered)throw new Exception("其他窗口正在准备运行库，请稍后再试。");
     using(var data=Assembly.GetExecutingAssembly().GetManifestResourceStream("package.zip"))
     using(var zip=new ZipArchive(data,ZipArchiveMode.Read))
     using(var hashes=new StreamReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("files.sha256")))
     using(var sha=SHA256.Create()){
      Directory.CreateDirectory(pack);
      string prefix=Path.GetFullPath(pack)+Path.DirectorySeparatorChar;
      string ln;while((ln=hashes.ReadLine())!=null){
       string expected=ln.Substring(0,64),rel=ln.Substring(66);
       string dst=Path.GetFullPath(Path.Combine(pack,rel.Replace('/',Path.DirectorySeparatorChar)));
       if(!dst.StartsWith(prefix,StringComparison.OrdinalIgnoreCase))throw new Exception("发行包路径异常。");
       if(File.Exists(dst)){using(var fs=File.OpenRead(dst)){if(Hex(sha.ComputeHash(fs))==expected)continue;}}
       var entry=zip.GetEntry(rel);if(entry==null)throw new Exception("发行包不完整。");
       Directory.CreateDirectory(Path.GetDirectoryName(dst));string temp=dst+"."+Guid.NewGuid().ToString("N")+".new";
       try{
        using(var src=entry.Open())using(var file=File.Create(temp)){src.CopyTo(file);}
        using(var file=File.OpenRead(temp)){if(Hex(sha.ComputeHash(file))!=expected)throw new Exception("文件校验失败："+rel);}
        if(File.Exists(dst))File.Replace(temp,dst,null);else File.Move(temp,dst);
       }finally{if(File.Exists(temp))File.Delete(temp);}
      }
     }
    }finally{if(entered)gate.ReleaseMutex();}
   }
   var pi=new ProcessStartInfo(Path.Combine(pack,check?@"gui\python.exe":@"gui\pythonw.exe"));
   pi.Arguments="-B -X utf8 \""+Path.Combine(pack,check?"portable_selfcheck.py":"portable_entry.py")+"\"";
   pi.WorkingDirectory=pack;pi.UseShellExecute=false;pi.CreateNoWindow=true;
   if(check){pi.RedirectStandardOutput=true;pi.RedirectStandardError=true;pi.StandardOutputEncoding=System.Text.Encoding.UTF8;pi.StandardErrorEncoding=System.Text.Encoding.UTF8;}
   using(var proc=Process.Start(pi)){
    if(check){var stdout=proc.StandardOutput.ReadToEndAsync();var stderr=proc.StandardError.ReadToEndAsync();proc.WaitForExit();
     File.WriteAllText(Path.Combine(home,"self-check.txt"),stdout.Result+"\r\n"+stderr.Result);
     return proc.ExitCode;}
   }
   return 0;
  }catch(Exception e){if(args.Length==0)MessageBox.Show(e.Message,"第七史诗 · 行动控制台",MessageBoxButtons.OK,MessageBoxIcon.Error);return 1;}
 }
}
