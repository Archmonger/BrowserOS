diff --git a/build/vs_toolchain.py b/build/vs_toolchain.py
index 88489da743..08546913b3 100755
--- a/build/vs_toolchain.py
+++ b/build/vs_toolchain.py
@@ -465,7 +465,7 @@ def _CopyDebugger(target_dir, target_cpu):
 
   # List of debug files that should be copied, the first element of the tuple is
   # the name of the file and the second indicates if it's optional.
-  debug_files = [('dbghelp.dll', False), ('dbgcore.dll', True),
+  debug_files = [('dbghelp.dll', True), ('dbgcore.dll', True),
                  ('symsrv.dll', True)]
   for debug_file, is_optional in debug_files:
     full_path = os.path.join(win_sdk_dir, 'Debuggers', target_cpu, debug_file)
