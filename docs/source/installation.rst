Installation
============

Installing req2flatpak is easy.
It is a simple python package with very few dependencies.
Multiple installation methods are available.


.. _running-your script-without installation:

Write your own Script that calls req2flatpak's Python API
---------------------------------------------------------

Writing your own script that calls req2flatpak's Python API is a great way to get started.
One of the easiest options to do so is as in the following exemplary ``build_module.py``:

.. literalinclude:: ../../tests/test_getting_started.py
   :start-after: example_getting_started_start
   :end-before: example_getting_started_end
   :prepend: #!/usr/bin/env -S uv run --script
   :language: python
   :dedent:


You can then execute your script as follows:

.. code-block:: bash

   # call the script via uv:
   uv run build_module.py

   # or make the script executable...
   chmod +x build_module.py

   # ...to be able to call it directly:
   ./build_module.py


The advantage of running the script using uv
(instead of calling python directly)
is that uv automatically installs the dependencies that your script needs.
This means you don't have to bother with any installation steps.


.. _running-without-installing:

Run req2flatpak's CLI
----------------------

Running req2flatpak using ``uvx`` or ``pipx`` is a great way to get started
with using req2flatpak's CLI.

For example:

.. code-block:: bash

   uvx req2flatpak --help
   pipx run req2flatpak --help


The benefit of running req2flatpak using uv or pipx is that these tools
automatically install all the dependencies that req2flatpak needs.
This means you don't have to bother with any installation steps.


Other installation methods
--------------------------

Since req2flatpak is just a regular python package,
many more options exist for how it can be installed.


Installing the Python Package
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

You can install req2flatpak as you would any other python package.

For example:

.. code-block:: bash

   pip install req2flatpak
   req2flatpak --help


The first command will install the latest release of req2flatpak.
The second command will display req2flatpak's help,
allowing you to verify that req2flatpak was installed successfully.


Installing from Git
^^^^^^^^^^^^^^^^^^^

It is possible to install req2flatpak from a git repository.
This installation method is useful if you want to install and test
a new, experimental version of req2flatpak that has not yet been officially released.

To install req2flatpak from a git repository, run this command:

.. code-block:: bash

   pip install git+https://github.com/johannesjh/req2flatpak


The above command will install req2flatpak from the git repository's main branch.

You can, of course, specify other git repositories,
for example in order to install from a forked repository of req2flatpak.
And it is possible to specify specific branches, commits and tags,
see `pip's documentation on VCS support <https://pip.pypa.io/en/stable/topics/vcs-support/>`_.


Running req2flatpak from local Source Code
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

If you want to work on req2flatpak's source code,
see :doc:`development` for how to set up a development environment.
