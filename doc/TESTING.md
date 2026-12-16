# MLC TESTING FRAMEWORK

See the [ts test guide](../lib/infra/ts/README.md) for the current implementation.
From the MLC project root, run `lib/infra/ts/ts test framework database`
to exercise the runner and the database API. To compare each case with
Python unittest, run `python3 lib/infra/ts/compare.py framework database`.
The notes below also describe planned features.

## OVERVIEW

This is a custom framework that Has never been used 
before. This is his first projectAnd will stand as 
a test to see whether or not it holds up on a real 
project. 
It's just like any other testing framework, except 
that for the fact that it's extremely simple, as 
it doesn't yet have support for test fixtures, and 
that it is made to test Projects written in shell 
script. Since shell script is mainly for writing 
single file ScriptsAnd not for writing full projects, 
testing Frameworks aren't as popular for the language 
as they are for others. That said testing Frameworks 
themselves are extremely simple, And so a DIY framework 
is not that hard to implement. As I said before this 
framework is relatively simpleBut it does have a cute a 
few key featuresBelow I will lift those features and 
talk about the implementation and design of the 
framework.

## FEATURES

- Support for naming tests
  - Give them a name when you write them
  - Then use that name when you call them
  - Or anywhere they need referencing
- Support test groups
- Support for conditional running of tests
  - If test a fails then test b or test group C are run
- New keywords:
  - tassert | ta
  - tasserteq | tae
  - tassertgt | tag
  - tassertlt | tal
  - toutput | to
- Environments
- CLÌ:
```bash
ts run <order>...
ts test (<test>|<group>)...
ts configure
```

## ABOUT

This section will talk a bit about each of the features and how they work. We'll start with the tests. A test is a file With shell script written in it That usually contains one of the assert statements that are provided with the framework. If the assert passes then the test passes. The tests are all kept in a directoryOf the project named test/unit-tests/ By default but this can be changed with the environment variable `$TS_TESTS_DIR`. Other variables include `$TS_FIXTURES_DIR`, `$TS_RUNS_DIR`, and `$TS_MANIFEST`. That directory will contain only the tests. Each files name will be the name of the test. It is recommended that a test name is all lowercase with - separated words and describesWhat is being tested. There is no file extension. The test directory will also contain a file Called test-manifest.json. This file will Define testRuns whichAre used for running one or more tests or test groupsIn a predetermined environment.An environment is determined by a test fixture.A texture fixture in this frameworkBy writing a fileWith a .fxtr extension. The syntax of the file is exactly like yml. When writing a fixture, You define variablesTrees and files. The variables will be set when the fixture is put in place, And any directory file structures that you specified will be built. When testing is finished, The variables will be unset and the Directory structures will be destroyed. Another type of file is a run order. A run order file ends in a . are you in extension, and again, is in yml format. To define a run order, you start by Defining The directory that the Testing will start in. From there you list a series of Steps. These Contain fixtures Test names, test group names, or actions, And when the Run happens, The steps are carried out in the order in which they were defined. Run orders are probably the best way for running tests in the framework.Another important file for the framework is groups.json, Which is located directly in the test directory. It's contents are just a json object With a single inner field Groups, Whose value is an array of objects. Each object represents a test group Contains three fields: ID, Fixture, Which is Optional, And can be set to none, And tests, Whose value is an array of strings, each representing a test. There is an additional file that can be includedIn the test directory Called runwhen.json. In this file the main object contains a single value "tests" Whose value is an array of objects Each representing a test with run conditions. The only fields for each object are id and A field Called run-conditions. This is where you set up conditional runs. The value for configure is an object with fields: 'after', 'before', 'with', 'onpass', And 'onfail'. The value for each is an array or else tbe String none. If it is set to an array. Inside the array Will Be Strings representing the ids of various Objects, such as tests groups and fixtures. The test listed will then run With the Given condition for the given Objects.
