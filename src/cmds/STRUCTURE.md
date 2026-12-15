## SRC STRUCTURE

Inside the commands folderThere are two folders one 
for each type of command, Or each First Command you 
need to create a Controller file in each folder 
llm-controller.sh and mcp-controller.sh. These will 
contain the functions llm and mcp. They will contain 
case statements That check $1 And divvy out the 
responsibilities for the different subcommands to 
separate Scripts. There needs to be a script that 
is run for each subcommand, And it is that commands 
controllers job of making sure that command is run 
when that subcommand is Called.
