' Opens the ZSTODO5 portal; starts the server hidden if it is not running.
Set sh = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
here = fso.GetParentFolderName(WScript.ScriptFullName)
Function Up()
  On Error Resume Next
  Set h = CreateObject("MSXML2.ServerXMLHTTP")
  h.setTimeouts 1000, 1000, 1000, 1000
  h.Open "GET", "http://127.0.0.1:8505/", False
  h.Send
  Up = (Err.Number = 0 And h.Status = 200)
End Function
If Not Up() Then
  sh.CurrentDirectory = here
  sh.Run """C:\Python314\pythonw.exe"" """ & here & "\app.py"" --no-browser", 0, False
  For i = 1 To 30
    WScript.Sleep 500
    If Up() Then Exit For
  Next
End If
sh.Run "http://127.0.0.1:8505/"
