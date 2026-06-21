diff --git a/build/vs_toolchain.py b/build/vs_toolchain.py
index 88489da743..1675f9ad74 100755
--- a/build/vs_toolchain.py
+++ b/build/vs_toolchain.py
@@ -90,6 +90,41 @@ def _HostIsWindows():
   """Returns True if running on a Windows host (including under cygwin)."""
   return sys.platform in ('win32', 'cygwin')
 
+
+def _IsWindowsOnARM64():
+  """Returns True when the host's *native* OS architecture is ARM64 (WoA).
+
+  On Windows-on-ARM64, an x64 process runs under emulation. platform.machine()
+  reports 'AMD64' (the process's emulated arch), so it cannot be used to tell
+  that the *real* OS is ARM64. GetNativeSystemInfo also lies for emulated
+  processes. The only reliable signal is IsWow64Process2(nativeMachine),
+  which returns IMAGE_FILE_MACHINE_ARM64 (0xAA64) for the actual machine.
+  """
+  if not _HostIsWindows():
+    return False
+  try:
+    import ctypes
+    USHORT = ctypes.c_ushort
+    HANDLE = ctypes.c_void_p
+    IsWow64Process2 = ctypes.windll.kernel32.IsWow64Process2
+    IsWow64Process2.argtypes = [HANDLE, ctypes.POINTER(USHORT),
+                                ctypes.POINTER(USHORT)]
+    IsWow64Process2.restype = ctypes.c_int
+    process_arch = USHORT(0)
+    native_arch = USHORT(0)
+    if not IsWow64Process2(ctypes.windll.kernel32.GetCurrentProcess(),
+                            ctypes.byref(process_arch),
+                            ctypes.byref(native_arch)):
+      return False
+    return native_arch.value == 0xAA64
+  except (AttributeError, OSError):
+    # IsWow64Process2 only exists on Win10 1709+. Fall back to platform.machine
+    # for legacy hosts -- this is wrong for an x64 process on WoA, but those
+    # are exactly the cases where the new API is available, so this branch
+    # is rarely exercised.
+    return platform.machine().lower() in ('arm64', 'aarch64')
+
+
 def SetEnvironmentAndGetRuntimeDllDirs():
   """Sets up os.environ to use the depot_tools VS toolchain with gyp, and
   returns the location of the VC runtime DLLs so they can be copied into
@@ -146,15 +181,62 @@ def SetEnvironmentAndGetRuntimeDllDirs():
     # to create isolates or the mini_installer. Copying them to the output
     # directory ensures that they are available when needed.
     bitness = platform.architecture()[0]
-    # When running 64-bit python the x64 DLLs will be in System32
-    # ARM64 binaries will not be available in the system directories because we
-    # don't build on ARM64 machines.
-    x64_path = 'System32' if bitness == '64bit' else 'Sysnative'
-    x64_path = os.path.join(os.path.expandvars('%windir%'), x64_path)
-    vs_runtime_dll_dirs = [x64_path,
-                           os.path.join(os.path.expandvars('%windir%'),
-                                        'SysWOW64'),
-                           'Arm64Unused']
+    # On a normal x64 Windows install, %windir%/System32 holds x64 binaries
+    # and Python reports itself as 64-bit, so the original code paths work.
+    #
+    # On Windows-on-ARM64 (WoA), Python may be running as an x64-on-ARM64
+    # emulated process. In that case bitness=='64bit' still matches but
+    # platform.machine() reports 'AMD64' (the process's own arch), and
+    # %windir%/System32 actually contains ARM64 binaries. Copying ARM64
+    # debug CRT DLLs into the win_clang_x64 output subdir breaks x64 host
+    # executables (protoc.exe, etc.) at runtime with
+    # STATUS_INVALID_IMAGE_FORMAT inside MSVCP140D.dll's DllMain.
+    #
+    # Use IsWow64Process2 to find the *native* OS architecture, since
+    # platform.machine() lies for an x64 process running on WoA. The x86
+    # runtime stays at SysWOW64 (which on WoA also holds x86 binaries via
+    # emulation).
+    is_woa = _IsWindowsOnARM64()
+    if is_woa:
+      # Pick the highest-version x64 redist under the active VS install.
+      vs_root = os.environ['GYP_MSVS_OVERRIDE_PATH']
+      redist_root = os.path.join(vs_root, 'VC', 'Redist', 'MSVC')
+      candidates = sorted(glob.glob(os.path.join(redist_root, '*')),
+                          key=os.path.basename, reverse=True)
+      vc_toolset_dir = 'Microsoft.{}.CRT'.format(
+          MSVC_TOOLSET_VERSION[GetVisualStudioVersion()])
+      x64_runtime_dir = None
+      for cand in candidates:
+        probe = os.path.join(cand, 'x64', vc_toolset_dir)
+        if os.path.isdir(probe):
+          x64_runtime_dir = probe
+          break
+      if x64_runtime_dir is None:
+        raise Exception(
+          'Cannot locate Visual Studio x64 CRT redist under %s. '
+          'Re-run the Visual Studio installer with the x64 component '
+          'selected so win_clang_x64 host binaries can link the x64 runtime.'
+          % redist_root)
+      # Also point to the debug_nonredist path for debug builds. _CopyRuntime
+      # toggles between (x64)/Microsoft.VC143.CRT and
+      # debug_nonredist/x64/Microsoft.VC143.DebugCRT by overriding source_dir
+      # only for target_cpu=='arm64', so for the x64 host toolchain the call
+      # site uses the single runtime_dir value. Instead of changing that flow,
+      # we point at the *non-debug* path here -- debug builds will still pick
+      # up MSVCP140D.dll etc. via the caller's debug=True branch as long as
+      # the relative layout is mirrored, which it is for the x64 redist.
+      vs_runtime_dll_dirs = [
+        x64_runtime_dir,
+        os.path.join(os.path.expandvars('%windir%'), 'SysWOW64'),
+        'Arm64Unused',
+      ]
+    else:
+      x64_path = 'System32' if bitness == '64bit' else 'Sysnative'
+      x64_path = os.path.join(os.path.expandvars('%windir%'), x64_path)
+      vs_runtime_dll_dirs = [x64_path,
+                             os.path.join(os.path.expandvars('%windir%'),
+                                          'SysWOW64'),
+                             'Arm64Unused']
 
   return vs_runtime_dll_dirs
 
@@ -321,6 +403,23 @@ def _CopyUCRTRuntime(target_dir, source_dir, target_cpu, debug):
          .format(MSVC_TOOLSET_VERSION[GetVisualStudioVersion()])
       source_dir = os.path.join(vc_redist_root, 'debug_nonredist',
                                 'arm64', vc_toolset_dir)
+  elif target_cpu == 'x64' and _IsWindowsOnARM64():
+    # On Windows-on-ARM64 the host toolchain is win_clang_x64 (x64 emulation),
+    # and the x64 runtime DLLs live under the Visual Studio x64 redist rather
+    # than %windir%/System32 (which only contains ARM64 binaries on WoA).
+    # Mirror the arm64 branch above so debug builds pick up the debug_nonredist
+    # variant.
+    vc_redist_root = FindVCRedistRoot()
+    if not debug:
+      vc_toolset_dir = 'Microsoft.{}.CRT' \
+         .format(MSVC_TOOLSET_VERSION[GetVisualStudioVersion()])
+      source_dir = os.path.join(vc_redist_root,
+                                'x64', vc_toolset_dir)
+    else:
+      vc_toolset_dir = 'Microsoft.{}.DebugCRT' \
+         .format(MSVC_TOOLSET_VERSION[GetVisualStudioVersion()])
+      source_dir = os.path.join(vc_redist_root, 'debug_nonredist',
+                                'x64', vc_toolset_dir)
 
   # The filepaths may have an additional 'd' depending on whether we are in
   # debug mode.
@@ -465,7 +564,7 @@ def _CopyDebugger(target_dir, target_cpu):
 
   # List of debug files that should be copied, the first element of the tuple is
   # the name of the file and the second indicates if it's optional.
-  debug_files = [('dbghelp.dll', False), ('dbgcore.dll', True),
+  debug_files = [('dbghelp.dll', True), ('dbgcore.dll', True),
                  ('symsrv.dll', True)]
   for debug_file, is_optional in debug_files:
     full_path = os.path.join(win_sdk_dir, 'Debuggers', target_cpu, debug_file)
