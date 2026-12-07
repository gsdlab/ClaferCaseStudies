# Automotive Body Domain Case Studies

Overview
--------
See the technical report [Case Studies on E/E Architectures for Power Window and Central Door Locks Systems](http://gsd.uwaterloo.ca/node/667) for the complete details for the power window and door locks case studies.

<!--See Jordan's thesis []() or the [SOSYM paper]() for synthesizing and exploring the candidate architectures for the two case studies-->

Dependencies
------------
* [Clafer tools](https://wiselab.uwaterloo.ca/clafer-tools-binary-distributions) v0.6.0: [clafersg](https://github.com/gsdlab/chocosolver) (formerly chocosolver), and [Clafer](https://github.com/gsdlab/clafer) for the optional compilation to JavaScript

The models were originally written for Clafer and chocosolver v0.4.3, and work with v0.5.5 as well.

Contributers
------------
* [Jordan Ross](http://gsd.uwaterloo.ca/j25ross)

Generating Instances
--------------------
clafersg compiles the .cfr file itself:
* Note: The models need integers up to 50,000, so their ``//# OPTIONS`` directive sets the integer range to -50,000..50,000, which clafersg reads from the model.
* Note: ``doorLocks.cfr-scope`` and ``powerWindow.cfr-scope`` narrow the scopes of ``endpoint`` and ``deployedFrom`` to what the models can use, which clafersg reads from next to the model. See [Scope Files](../../../README.md#scope-files).
* Note: With 0.5.5, the models were compiled first with ``clafer -m choco <model file name>.cfr``, and chocosolver ran on the generated ``.js`` file. clafersg 0.6.0 accepts the ``.js`` file as well, with the same instances.

Commands:
* The first instance: ``clafersg --file=<model file name>.cfr -n 1 --output=<instance output file>``
* All non-optimal instances: ``clafersg --file=<model file name>.cfr --output=<instance output file>``
  * Note: To give Java more heap, run ``java -Xmx3g -jar <path to clafersg.jar>`` instead of ``clafersg``. The first instance of each model needs less than 1 GB.
* All optimal instances: uncomment the optimization goals at the end of the model and run ``clafersg --file=<model file name>.cfr --moo --output=<instance output file>``
  * Note: The timing requirements (``TimingRequirements``) are optional integers left open for the engineer, so every optimal instance repeats for each of their values. Give them values or remove them, or limit the number of instances with ``-n``.
  * For example, the single-door model (``driverPowerWindow.cfr``) with ``BasicEndToEndLatency -> integer = 500`` and the other two timing requirements removed (multiplicity ``0``) has 9 optimal instances with a mass of 837, a part cost of 223, a warranty cost of 6452, and a latency margin of 440 to 445, as reported in Table 10 of J. A. Ross et al., "Synthesis and exploration of multi-level, multi-perspective architectures of automotive embedded systems", SoSyM, 2019.

