## : mlc :--: MCP-LLM-CLI

<← ABOUT ~>

 This CLI is made up of Scripts Containing functions 
 which exposed commands That do things like start 
 llama, Ollama servers, set environment variables, 
 Etc. Together they create an interface forConfiguring 
 And fine-tuning the parametersA serverOr serversAnd 
 then running them later with a Quick Command. On the 
 back end they use llama server and a llama together, 
 And a single server can be made up of models Running 
 on both. 

<~ COMMANDS ~>

...


<~ TODO ~>

```bash
# For the last five commands, The entire command can be 
# prepended By mlc Turning the command into a subcommand. 
# Either form will work.
$ mlc lscmds
$ mlc lookup (-i|[--json|-j] <query)
$ llm arg [--create|-c <type>] ([--remove|-r <optarg>[::<optarg>]...] [--add|-a <optarg>[::<optarg>]...]) | <optarg>[::<optarg>]... [--id ]<id>
$ llm add [--largs|-l --oargs|-o] [--port|-p] [ (--hf|-H)[ --owner|-u <owner>]| (--llama|-L) | (--ollama|-O) ] <nickname> <repo/name>
$ llm grp [--largs|-l --oargs|-o] [--create|-c] <grp-name> <nickname>[::<nickname>]...
$ llm srv [--largs|-l --oargs|-o] [-m|--mcp <grp>] -- <srvr-name> (<modelfile>|<launcher-name>|<launcher-grp>)...
$ llm srv --rm <id>... <srvr-name>
$ llm run [--cache-only|-c] <srvr-name>  
$ mcp add <mcp-name> <url>
$ mcp grp <grp-name> <mcp>[::<mcp>]...
```

<~ WORKFLOWS ~>
The user first calls `mlc lscmds` To get a list of all 
commands, And a one sentence description for each. 
From there there are three main workflows. For more 
precisely there are three different things to configure. 
You can figure an opts set, A tools group, Or start 
grouping models. The process of grouping models is a 
little more complicated and involves a few steps,
 so we'll save that for Last.
First of all we'll talk about configuring an options 
group Or option set. An option set is a group of 
options from one of the back ends, Either llama server 
Or ollama. The entire group is for one back end or the 
other. you not mix ollama options With llama server 
options. You create themBy running the `llm arg` 
Command as shown above. To make a new group of 
options, You supply the --create option to the command. 
Then you supply the typeAs the ARG for that option. 
This will be either "l" or "o", Depending on which 
back end you want to Target. Now is the part where 
you actually add Or remove the options. Obviously 
on the first time you can only add options. You do 
this Either by using the --add Option With an option 
string Containing either an option and its arguments, 
Or just the option by itself in the case of a flag 
style option. The option will be wrapped in single 
quotes. If you need to contain quotes inside The 
option string, It is preferred that you use double 
quotes for these. If you need to use single quotes, 
you can Escape each with a \ Character. An example 
would be '--opt \'arg\''. A singleCommand can 
contain up toAnd one delete Clause. Or instead it 
can contain a single Options string With neither The 
--add nor the --delete option preceding it. In this 
case it is assumed to be Added to the Group. As a 
rule, however, if you include add or delete, You 
cannot include an extra option string with neither 
Option Preceeding it.
Finally, after all option strings have been 
included, You will in the command by adding an ID. 
You can add the option `--id <id>`, Or else you can 
just add it like `<id>`. Either way this is just a 
string containing all characters That you want the 
option string to be Known by And identified by in 
future commands.
An option string will be either a single option 
and it's argument, If it has one, Or else more than 
one of these separated by :: Instances with no 
spaces, Such as `'--opt1 arg::--opt2::-o'`. Each 
time you add one of these options strings to A 
resulting option string That already exists with 
an ID, Then that string that you added will be 
added as a substring of the resulting Option string 
for that ID. If the ID's options string already 
contains options A and B, In your command adds a 
string with C and D, Then the option string that 
results will be of the form A::B::C::D. Another word 
about Passing the type: This only needs to be done 
once the first time you reference an IDAs an argument 
to the `--create` option. Once this is doneProgram 
knows what type the ID is, so it doesn't need to be 
referenced any further. 
A group of options like this with an Associated 
ID will be called an options stringAnytime it is 
referenced below. These strings are used in other 
commands so it will come up again as you read.
Next we will concern ourselves with 
adding MCP servers. This is done in the 
same way as for adding options. You Add a 
server to Be referenced by the program by giving 
it an ID, And then you can create a group which 
itself has an ID and contains one or more server 
locations. Then you reference that group, or 
just individual server IDs if that's what you 
need, in other commands, to add it to servers or 
to do anything else with it that you need. Let's 
look at the process more closely. There are two 
commands we need to discuss. The first is 
`mcp add`. This is the one where you give 
individual mCP and ID. You just enter the ID and 
URL, and an entry is made in the database with 
this info, So that any time you use the ID in 
future commands, it will reference that URL. You 
then can use these IDs in the other command to 
create a new group, or add it to a group that 
you've already created. This is done in exactly 
the same way as for the options and options groups 
above. Let's say you have three MCP servers that 
you've given the IDs "one", "two", and "three", 
respectively, and you want to add them to a group 
that you've already created with the ID "mygroup". 
You would then use the following command: 

`mcp grp 'mygroup' 'one::two::three'` 

...and all three would be added to "mygroup". 
That is just about everything there is to know 
concerning the `mcp` command.
What comes next is the full workflow 
for creating servers. This will build on 
concept we've already covered: Grouping.This 
tutorial has already shown you how to make 
groups, such as options groups and mCP 
server groups. IDs for each of these 
will be used in the following commands to 
add or remove their respective items. This 
entire workflow is basically summed up by saying 
that each commandNonetheless by grouping its elements 
or else hy acting on that group that was created 
in the last. We'll start with the top command and 
work our way down and the groups will get bigger 
as we go. We start with the command `llm add`. 
This is used for adding A single Model. More 
precisely, it creates a command to serve that 
model Wwith one of the supplied backends and 
stores that command in the database. Later on when 
that model is ready to be served, This command will 
be looked up and used. This is your first chance to 
add mCP servers And option strings. Any that you 
add will be added to that command. You will also 
add a backend hereTo specify which command will be 
used to call that model. In total, you have four 
options. The options are llama-server, ollama, or 
the hugging face variety for either of those two. 
Each of the two back ends provides for the option 
to launch models directly off of the hugging face 
website. You can either Supply just the option for 
one of the two back ends, Or you can supply one of 
those two options along with the --hf option To 
use that back end to launch a hugging face model 
directly. You can also use the HF option by itself 
and the program will pick the backend for you, 
depending on the inclusion of the `--owner` 
option, or the lack thereof. If you include the 
`--owner` option along with the `--hf` option 
and no back-end option is included, Then `Ollama` 
will be used. The exact same setup without the 
owner option will use `llama-server`. If you've 
entered this command correctly you should see 
output containing details about the 
launcher that you've created. That's pretty 
much it for this command except to add 
that all of the short options for picking the 
backend Configuration use capital letters. This 
is done on purpose so that when looking at 
these commands at a glanceYou can 
quickly parse it in your mind 
and know exactly what is 
going on.
Once you have added All of the 
models that you want with their 
various backends and configurations, 
in the program has stored a command for 
each in its database, It's time to start 
grouping these models into model groups that 
can be called together on the command line and 
run all at once with a single command. We do this 
using the `llm grp` command and subcommand. This 
command just creates an entry in another database 
table, which groups all of these model-launch 
configurations (We will call them launchers going 
forward in this explanation. A launcher will refer 
to the command to call a model With a certain 
backend and all of the associated configurations. 
These are referred to by their ID or nickname And 
are the output or result of the last command that 
we talked about, `llm add`.) Creating a new group 
and adding to a group that has been previously 
created both use the same command, `llm grp`. The 
purpose of an instance to this end is defined by 
the inclusion of the `--create` option, or the 
lack thereof. If you include the `--create` option, 
then the command knows that you are making a new 
groupAnd to add all of these launchers in that new 
group. If it is omitted the command expects the 
group already to have been made. If it is not 
already in the database and the option is omitted, 
then the command will fail and exit with an error 
status. If the opposite is true and you use the 
`--create` option when there is already an 
argument with that ID in the database, Then the 
previous entry will be erased in overwritten 
with a new entry containing the launchers you 
have included for that command. In either 
instance, be careful about when to use and when 
not to use the `--create` option. Once all options 
are given in the command, You only need to supply 
the ID For the group And a launchers-string. A 
launchers-string is the same thing as an 
options-string and a servers-string for mCP 
servers. You list all servers With double colons 
and no spaces between in the form of 
`launcher:launcher...` and surround the whole 
thing with single quotes. You will know you 
have entered the command correctly if the 
output shows details about the group that 
you created. And that's everything there 
is to know about using this command. There 
is one final note. You probably noticed in the 
synopsis for `llm grp` above, you can again add 
configurations such as mCP servers-strings or 
options-strings. This can actually be done at 
every levelAnd at every step of the process. 
You can add them when creating a launcher, when 
creating a group, or when creating a server. 
Just know that when adding configurations at 
a new level that it will overwrite the 
configurations from the level before. So if you 
add configurations to your Launchers group, 
those will overtake the launcher configurations, 
and they will not be given. They will still be 
connected to your launcher so the next time you 
use it they will still be there. They will just 
take a back seat in this particular group. The 
same is true at every step 
in the process.
The last two commands we will 
talk about deal with actually creating 
and running servers. These are `llm srv` and 
`llm run`. In order to best understand these 
two commands, you will need to know the program's 
concept of a server. A server in this program is 
actually One to however many servers you have 
defined with the `llm add` command. Remember 
that every time you run `llm add` You are in 
effect adding a command to launch a server. At 
some point all these commands need to be run. 
That's what these next two commands are. Actually 
that's what the second command is. The First 
command will set up a server as it is defined 
by this program, And the second command will 
run a server that you've already set up. 
Both are fairly easy to 
explain.
In the case of 
`llm srv`, You just 
add the options for whatever 
configurations you want, if you want 
them (Remember that these will override any 
configurations that you've added earlier, so 
be careful), Then provide an ID for the server and 
whatever items you want to be served. The items 
can either be The name of a model file, In which 
case an anonymous launcher, With no ID will be 
created on the spot (This method is not recommended 
as there is no way of removing that model from the 
server), A launcher ID To add a previously 
configured launcher, Or a launcher group ID to add 
a group. And that's it your server is created and 
stored In the database with the name you've given 
it. Calling run later with that ID should launch 
the server. 
`llm run` Is the 
simplest command of 
all. You just give it a server 
name and Let It Go. Heading enter on the 
command will launch the server, And all of the 
background servers that you've configured with 
All of the configurations that you have set up 
thus far On those servers. Alternatively, you 
can run in cash only mode By providing the 
`--cache-only` option. This doesn't actually 
run anything. Instead all of the configurations 
are prepared. Mainly all the models in each of 
the commands are downloadeAnd added to 
the proper directory. The directory 
where models are saved when 
this and other commands are 
run is configured with 
the environment variable 
`$MLC_MODEL_DIR`.
One command that I almost 
forgot is `mlc lookup`. You can either 
feed this command a queryContaining a reference 
to one of your objects, Or you can leave the query 
field blank and just enter - eye afteThe subcommand 
to get an interactive menu. If you choose to end the 
command with a query, There are a couple things to 
know. First of all, you can precede the query with 
the `--json` Option to get the output in Json format. 
Otherwise it's just a plain old classic list 
containing the details about the object you queried. 
You can also put theRecursive option in For items 
like groups that contain sub items in order to get 
the details for all sub 
items as well.
A query Has a certain 
format that you need to write 
it in. If it does not follow this 
format then it will not be accepted by 
the program. The format Is giving using dot 
notation, Where the overall string will be made 
up in the form of `word.word.word...` Each word will 
refer to an item or items that are assets of the 
current program, Or in other words items that you've 
previously saved on the device. As a rule if you start 
from the right of the query each object will be 
contained in the object to the left of it. The object 
on the far left therefore we'll have the most General 
scope and will always be the word "objects". This refers 
to all objects on the device, And contains anything 
and everything you've saved with this program. The 
next word will denote the type of object and will 
be one of the following words: mcp-servers, 
mcp-server-groups, olrgs, llargs, launchers, 
launcher-groups, or servers. You can have more 
than one of these words In a row, So long as they 
follow the rule that the one contains the other. 
For example you might have:
`Launcher-groups.mygroup.launchers` 
Notice that the middle word here is mygroup This 
would refer to the ID given to an actual group on 
the device. Each time you have a word referring 
to a type of object, That word should be followed 
by an instance of that type that you are looking 
for. It is in this format that you can change them 
togetherIn the form of `type.instance.type.instance...` 
The final instance in the query is the instance 
who's details will be returned by the program. 
If you in the query with a typeThen the results 
will return all instances of that type on the 
device that the program can find. 
The interactive 
menu is pretty self-explanatory. 
The terminal will be overtaken and look 
like the theme has changed. The background 
color and text color of the entire terminal will 
change as it does when entering The GitHub co-pilot 
CLI. The terminal will be displayed in the same 
color as the background for that cli's interface. 
Old text list options that have not been clicked 
on yet will be displayed in red, and the text for 
the items which have been previously clicked on 
will be displayed in Orange. Once you click on 
the final instance in the menus it will take you 
to a results page, All of which are displayed in 
the same gray with green text. Every selectable 
list item, Will call them buttons, Will be outlined 
with a thin black outline. The buttons will have 
about twice the height of the text inside them, 
and we'll have a width almost the size of the 
terminals width with with a little bit of padding 
on each side. You'll start out with a list that 
has only one item: objects. Selecting objects will 
give a list with two items: 'All IDs' and 'By Type'. 
Clicking all IDs will give a list of every single 
ID or nickname for every item that has been created 
by the user in the entire system. For older systems 
this list can get pretty long and be hard to navigate, 
So by type can be chosen as well which gives a list 
for all of the possible object types in the program. 
These are the same types that were listed above: 
mcp-servers, mcp-server-groups, olrgs, llargs, 
launchers, launcher-groups, and servers. Selecting 
any of these types willGive a list of instant IDs 
for that type. Selecting an ID will display the 
full details for the item instance with that ID. 
The detailed page for an instance will be displayed 
in an interactive selectable accordion type Pattern 
where The contents for a group will be a list of IDs 
For all items Contained in that group. Clicking on 
any of the IDS in that list will expand it to show 
the details for the item with that ID. If that item 
is itself a group, A list will Again be displayed. 
These lists will be displayed alongside any other 
details for that Group item. It's page will have a 
listing of its details and at the bottom 
there will be a section labeled 
":ITEMS:" Which contains the 
list. This will be 
the case for 
all group 
items.

<~ IMPLEMENTATION ~>

