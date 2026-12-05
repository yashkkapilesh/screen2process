# Record a terminal demo GIF with vhs (https://github.com/charmbracelet/vhs):
#   pip install -e . && vhs docs/demo.tape
Output docs/demo.gif
Set FontSize 16
Set Width 1200
Set Height 760
Set Theme "GitHub Dark"
Set TypingSpeed 40ms

Type "screen2process --demo | head -30"
Enter
Sleep 4s
Type "screen2process examples/invoice-entry.json --out-dir process -q; ls process"
Enter
Sleep 3s
