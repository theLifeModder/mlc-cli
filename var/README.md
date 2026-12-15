## ENV VARS DIRECTORY

This directory will be used for scripts that export 
environment variablesFor the MLC CLI. Some scripts 
might contain multiple exports While others will be 
reserved for a single export and will be written to 
by a program that continuously appends New lines 
exporting the same variable to the end of the file. 
This is how the value will be changed as the last 
line is really the only one that will matter. In 
these instances you might have a single file that 
writes exports the same variable 100 times on 100 
different lines. Eventually however a maintenance 
script or function will come along and delete all 
lines except for the last one moving that to the 
top.
