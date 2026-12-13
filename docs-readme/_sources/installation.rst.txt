Installation
============

Installing req2flatpak is easy.
It is a simple python package with very few dependencies.
Multiple installation methods are available.


.. _running-your script-without installation:

Write your own Script that calls req2flatpak's Python API
---------------------------------------------------------

It is possible to just start using req2flatpak's API without any explicit installation steps
by writing a script as in the following example ``build_module.py``:

.. literalinclude:: ../../README.rst
   :start-after: :name: docs_readme_python
   :end-before: .. docs_readme_python_end
   :language: python
   :dedent: 3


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
This means you get started quickly without having to bother with installation steps.


.. _running-without-installing:

Run req2flatpak's CLI
----------------------

It is possible to start using req2flatpak's CLI without any explicit installation stepts
by executing req2flatpak using ``uvx`` or ``pipx``.
You could, for example, write a Makefile with commands that invoke req2flatpak
through uvx or pipx, e.g.:

.. code-block:: bash

   uvx req2flatpak --help
   pipx run req2flatpak --help


The benefit of running req2flatpak using uv or pipx is that these tools
automatically install all the dependencies that req2flatpak needs.
This means you get started quickly without having to bother with installation steps.

For how to use the CLI, see :doc:`cli`.


Other installation methods
--------------------------

Since req2flatpak is just a regular python package,
many more options exist for how you can install it on your system.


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
