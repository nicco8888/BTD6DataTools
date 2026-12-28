using System;
using System.IO;
using System.IO.Compression;
using System.Diagnostics;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("BTD6 Field Guide Setup")]
[assembly: AssemblyProduct("BTD6 Field Guide")]
[assembly: AssemblyVersion("0.2.0.0")]
[assembly: AssemblyFileVersion("0.2.0.0")]

static class Setup {
    const string Name = "BTD6 Field Guide";
    const string Marker = ".fieldguide-install";
    const string UninstallKey = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\BTD6FieldGuide";
    static string Target { get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "Programs", Name); } }
    static string Shortcut { get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs), Name + ".lnk"); } }
    static string Python(string folder) { return Path.Combine(folder, "pythonw.exe"); }
    static string Icon(string folder) { return Path.Combine(folder, @"Lib\site-packages\btd6tools\ui\fieldguide.ico"); }
    const string Args = "-I -B -m btd6tools.installed";

    static void RequireOwned(string path) {
        if (!File.Exists(Path.Combine(path, Marker)) ||
            (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
            throw new IOException("The installation folder is not recognized. No files were removed: " + path);
    }
    static void Extract(string path) {
        if (Directory.Exists(path) || File.Exists(path)) throw new IOException("Extraction target must not exist.");
        Directory.CreateDirectory(path);
        using (Stream payload = Assembly.GetExecutingAssembly().GetManifestResourceStream("payload.zip"))
        using (var archive = new ZipArchive(payload, ZipArchiveMode.Read)) {
            string prefix = Path.GetFullPath(path) + Path.DirectorySeparatorChar;
            foreach (var entry in archive.Entries) {
                string file = Path.GetFullPath(Path.Combine(path, entry.FullName));
                if (!file.StartsWith(prefix, StringComparison.OrdinalIgnoreCase))
                    throw new IOException("Invalid package path.");
                if (entry.Name.Length == 0) Directory.CreateDirectory(file);
                else {
                    Directory.CreateDirectory(Path.GetDirectoryName(file));
                    entry.ExtractToFile(file);
                }
            }
        }
        File.WriteAllText(Path.Combine(path, Marker), "BTD6 Field Guide 0.2.0");
    }
    static void Register() {
        Directory.CreateDirectory(Path.GetDirectoryName(Shortcut));
        Type shellType = Type.GetTypeFromProgID("WScript.Shell");
        dynamic shell = Activator.CreateInstance(shellType);
        dynamic link = shell.CreateShortcut(Shortcut);
        link.TargetPath = Python(Target);
        link.Arguments = Args;
        link.WorkingDirectory = Target;
        link.IconLocation = Icon(Target) + ",0";
        link.Description = Name;
        link.Save();
        using (var key = Registry.CurrentUser.CreateSubKey(UninstallKey)) {
            key.SetValue("DisplayName", Name);
            key.SetValue("DisplayVersion", "0.2.0");
            key.SetValue("DisplayIcon", Icon(Target));
            key.SetValue("InstallLocation", Target);
            key.SetValue("UninstallString", "\"" + Path.Combine(Target, "Uninstall.exe") + "\"");
            key.SetValue("NoModify", 1, RegistryValueKind.DWord);
            key.SetValue("NoRepair", 1, RegistryValueKind.DWord);
        }
    }
    static void Install() {
        string target = Target, suffix = Guid.NewGuid().ToString("N");
        string stage = target + ".stage-" + suffix, backup = target + ".backup-" + suffix;
        if (Directory.Exists(target)) RequireOwned(target);
        Directory.CreateDirectory(Path.GetDirectoryName(target));
        try {
            Extract(stage);
            if (Directory.Exists(target)) Directory.Move(target, backup);
            try { Directory.Move(stage, target); }
            catch { if (Directory.Exists(backup)) Directory.Move(backup, target); throw; }
            try { Register(); }
            catch {
                Directory.Move(target, stage);
                if (Directory.Exists(backup)) Directory.Move(backup, target);
                throw;
            }
            if (Directory.Exists(backup)) {
                try { RequireOwned(backup); Directory.Delete(backup, true); }
                catch (IOException) { /* Old runtime may still be in use. */ }
                catch (UnauthorizedAccessException) { }
            }
        } finally {
            if (Directory.Exists(stage)) Directory.Delete(stage, true);
        }
    }
    static void Uninstall(string[] args) {
        if (args.Length == 2 && args[0] == "--remove") {
            try { Process.GetProcessById(Int32.Parse(args[1])).WaitForExit(); } catch (ArgumentException) { }
            if (Directory.Exists(Target)) { RequireOwned(Target); Directory.Delete(Target, true); }
            if (File.Exists(Shortcut)) File.Delete(Shortcut);
            Registry.CurrentUser.DeleteSubKeyTree(UninstallKey, false);
            MessageBox.Show("Field Guide removed. Your snapshots and preferences were kept.", Name);
            return;
        }
        RequireOwned(Target);
        if (MessageBox.Show("Remove BTD6 Field Guide? Your snapshots and preferences will be kept. Close the guide first.",
            Name, MessageBoxButtons.YesNo, MessageBoxIcon.Question) != DialogResult.Yes) return;
        string temp = Path.Combine(Path.GetTempPath(), "BTD6-uninstall-" + Guid.NewGuid().ToString("N") + ".exe");
        File.Copy(Assembly.GetExecutingAssembly().Location, temp);
        Process.Start(temp, "--remove " + Process.GetCurrentProcess().Id);
    }
    [STAThread]
    static int Main(string[] args) {
        Application.EnableVisualStyles();
        try {
#if UNINSTALLER
            Uninstall(args);
#else
            if (args.Length == 2 && args[0] == "--extract") { Extract(args[1]); return 0; }
            if (!Environment.Is64BitOperatingSystem) throw new PlatformNotSupportedException("64-bit Windows is required.");
            if (MessageBox.Show("Install BTD6 Field Guide for your Windows account?\n\nPython and all guide dependencies are included. Steam BTD6 must be installed separately.\n\nClose an existing guide before updating.",
                Name + " Setup", MessageBoxButtons.OKCancel, MessageBoxIcon.Information) != DialogResult.OK) return 0;
            Cursor.Current = Cursors.WaitCursor;
            Install();
            Cursor.Current = Cursors.Default;
            if (MessageBox.Show("Installation complete. Field Guide is available in the Start menu.\n\nOpen now? The first launch builds a snapshot from your installed game.", Name,
                MessageBoxButtons.YesNo, MessageBoxIcon.Information) == DialogResult.Yes)
                Process.Start(new ProcessStartInfo(Python(Target), Args) { WorkingDirectory = Target });
#endif
            return 0;
        } catch (Exception ex) {
            if (args.Length == 2 && args[0] == "--extract") { Console.Error.WriteLine(ex); return 1; }
            MessageBox.Show(ex.Message + "\n\nClose the guide if it is running, then retry.", Name, MessageBoxButtons.OK, MessageBoxIcon.Error);
            return 1;
        }
    }
}
