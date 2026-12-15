# <~ MLC PROJECT CLI ~>

## ABOUT:

This CLI is just for this project. The project has its own CLI which will only be active when inside the project. It isn't anything fancy say few commands that do routine maintenance and upkeep tasks throughout the project. A list of the commands are below.

<~ CMDS ~>

`mlcp version (up <n>|change <new>)`

  - up will increment the version number
  - the number after can be from 1 to 3
  - besides which digit gets incremented
  - one will increment the last number
  - change takes a whole new string
  - that becomes the new version string

`mlcp test (run <tests>|status)`

  - run is for running test Suites
  - a group of tests is defined by an ID
  - run <test> takes the ID
  - status just displays the results of the last run 