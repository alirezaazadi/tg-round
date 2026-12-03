on run
	set converter to quoted form of POSIX path of (path to resource "tg-round.sh")
	set prompt to "Round videos are sent through your own Telegram bot." & return & return & "1. In Telegram, message @BotFather, send /newbot and copy the token." & return & "2. Open your new bot and press Start." & return & "3. Paste the token below." & return & return & "After that, drop videos onto this icon."
	set tokenText to text returned of (display dialog prompt default answer "" with hidden answer buttons {"Cancel", "Save"} default button 2 with title "Telegram Round")
	try
		display dialog (do shell script "printf %s " & quoted form of tokenText & " | " & converter & " --setup") buttons {"OK"} default button 1 with title "Telegram Round"
	on error errText
		display dialog errText buttons {"OK"} default button 1 with title "Telegram Round" with icon stop
	end try
end run

on open droppedItems
	set converter to quoted form of POSIX path of (path to resource "tg-round.sh")
	set made to {}
	repeat with f in droppedItems
		try
			set end of made to (do shell script converter & " " & quoted form of POSIX path of f)
		on error errText
			display dialog "Failed: " & (POSIX path of f) & return & return & errText buttons {"OK"} default button 1 with title "Telegram Round" with icon stop
		end try
	end repeat
	if made is {} then return
	if (do shell script "test -f ~/.config/tg-round.env && echo yes || echo no") is "yes" then
		display dialog "Sent " & (count made) & " round video(s) to your bot chat. Forward them from there." buttons {"OK"} default button 1 with title "Telegram Round"
	else
		set choice to button returned of (display dialog "Saved " & (count made) & " square video(s). Not sent: no ~/.config/tg-round.env, so Telegram will show them as normal videos." buttons {"Show in Finder", "OK"} default button 2 with title "Telegram Round")
		if choice is "Show in Finder" then do shell script "open -R " & quoted form of (last item of made)
	end if
end open
