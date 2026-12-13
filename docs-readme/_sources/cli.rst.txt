Commandline Interface (CLI)
===========================

req2flatpak comes with a simple commandline interface
that covers basic usage
and makes it easy to get started.
For more flexibility, we recommend using the python API instead,
see :doc:`api`.
With the python API, a script can automate several of the steps below,
for example reading the platform from the runtime and generating the build module.

This page describes how to use req2flatpak for a flatpak app,
from your requirements to the build module in your manifest:

#. Resolve and pin the requirements.
#. Specify the target platform, preferably by reading it from the flatpak runtime.
#. Generate the build module.
#. Include the build module in your manifest.
#. Update when a new runtime is released.

In short, steps 2 and 3 look like this:

.. literalinclude:: ../../README.rst
   :start-after: :name: docs_readme_cli_platform_info
   :end-before: .. docs_readme_cli_platform_info_end
   :language: bash
   :dedent: 3

.. literalinclude:: ../../README.rst
   :start-after: :name: docs_readme_cli_generate
   :end-before: .. docs_readme_cli_generate_end
   :language: bash
   :dedent: 3


.. _pinning-requirements:

1. Resolve and pin the requirements
-----------------------------------

req2flatpak does not resolve or pin dependencies.
Instead, it expects fully resolved and pinned requirements.
See section :ref:`specifying-requirements` for how to specify requirements
so they are are fully resolved, pinned, and match your target platform.

req2flatpak reads the pinned requirements from a ``requirements.txt`` file,
which you specify using ``--requirements-file`` (``-r``).
Use ``-r -`` to read the file from standard input.
You can also specify individual packages using ``--requirements``,
for example ``--requirements 'requests==2.0' 'idna==3.7'``.


.. _choose-target-platform:

2. Specify the target platform
------------------------------

The target platform describes the system on which the python packages will be used:
the python version, the system architecture and the wheel tags that the system supports.
req2flatpak uses it to choose downloads that are compatible with this system.
Use the python version of the flatpak runtime that your app runs on.
There are three ways to specify a target platform.
You pass the result to req2flatpak in the next step, using the option ``--target-platforms`` (``-t``).
Create one target platform for each architecture that you build for.


.. _cli-platform-from-string:

Specify the Platform quickly as a Platform String
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

The quickest way for specifying the target platform is a simple string format, ``<python_version>-<architecture>``:

- The python version is specified as, e.g., ``cp313`` for cpython 3.13 or ``cp314`` for cpython 3.14, and so on.
  The prefix ``cp`` is optional, so ``314-x86_64`` works as well.
  Only cpython is supported.
- The system architecture can either be ``x86_64`` or ``aarch64``.

To specify several platforms, list them after ``-t``, separated by spaces,
as in, for example, ``-t 314-x86_64 314-aarch64``.

Note that such a platform is an approximation:
req2flatpak will approximatly estimate the platform tags that the target platform likely supports.
If the packages that your app requires include binary code (e.g., if parts of the package are build in C or C++),
then you may want to specify the platform in a more precise way
by reading infos from the actual flatpak runtime platform that you are targeting,
as shown in the next section.



.. _cli-platform-from-runtime:

Record infos from a flatpak runtime
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

This is the most exact way, and it is what we recommend for wheels that contain binary code.
req2flatpak can read platform infos from an installed flatpak runtime and save the infos to a file.

For this, run ``req2flatpak --platform-info REF``, where ``REF`` is the ref of the flatpak runtime.
The ref has the form ``NAME/ARCH/BRANCH``, where an empty ``ARCH`` is the architecture of this machine.
The options ``--user``, ``--system`` and ``--installation`` choose the flatpak installation;
if the runtime is installed in more than one, the user installation is used by default,
falling back to the system installation, and a warning is logged.
As an example, the following commands install the GNOME runtime in branch ``51``
and read its platform information:

.. code-block:: bash

   flatpak install --user flathub org.gnome.Platform//51

.. literalinclude:: ../../README.rst
   :start-after: :name: docs_readme_cli_platform_info
   :end-before: .. docs_readme_cli_platform_info_end
   :language: bash
   :dedent: 3

To read the platform for another runtime architecture than the one of your machine,
for example aarch64 on an x86_64 machine, install the runtime for this architecture as well
(its ref is, for example, ``org.gnome.Platform/aarch64/51``),
and run the same command with this ref.
Your machine must be able to run programs of the other architecture, which needs an emulator.
Without an emulator, req2flatpak stops with an error (flatpak reports ``Exec format error``).
As an example, on Ubuntu and Debian the package ``qemu-user-binfmt`` provides such an emulator.
After installing it, you can read platform information of, for example, the aarch64 runtime, even if you are on an x86 machine.

We recommend to check the recorded platform info files into your repository.
This way the platform information does not need to be re-generated every time that you run req2flatpak,
but can quickly be read from file, as shown in the next section.


.. _cli-platform-from-file:

Read infos from a pre-recorded platform info file
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

A platform info file contains the python version, the wheel tags and the python packages of a runtime, and it describes exactly one architecture.
The previous section shows how to create such a file.

To read infos from a pre-recorded platform info file, pass it as target platform, for example ``-t org.gnome.Platform-51-x86_64.platforminfo.json``.
(Note, a platform name is treated as a file if the file exists or if it ends with ``.json``, ``.yaml`` or ``.yml``).

A platform info file looks like this:

.. literalinclude:: ../../tests/test_docs_cli.py
   :start-after: docs_cli_platform_info_file_start
   :end-before: docs_cli_platform_info_file_end
   :language: json
   :dedent:

\...note that the list of tags has been shortened in the above output
because the list of tags is more than a thousand lines long.
The fields ``arch``, ``glibc_version``, ``runtime`` and ``installed_packages``
are only present if they are known.
Python packages that the runtime provides are listed with their normalized names.


.. _cli-generate-build-module:

3. Generate the build module
----------------------------

Run req2flatpak with your requirements and your target platforms.
req2flatpak queries PyPI about available downloads,
chooses suitable downloads for each of the target platforms,
and generates a flatpak-builder build module.
The option ``-o`` writes the build module to a file.

As an example, the following command uses the platform info files from the previous step
and writes the build module to ``python3-packages.json``:

.. literalinclude:: ../../README.rst
   :start-after: :name: docs_readme_cli_generate
   :end-before: .. docs_readme_cli_generate_end
   :language: bash
   :dedent: 3

Note that the commandline interface installs all packages of your requirements file,
including packages that the runtime provides already.
It does not filter them out automatically.
To leave them out, see :ref:`cli-skip-packages`.

We recommend to check the generated build module into your repository.
Then the flatpak build of your app does not need to run req2flatpak
(and does not need to query PyPI), which speeds up the builds.
It is also required if you publish your app on Flathub,
because Flathub requires static flatpak build manifests.



4. Include the build module in your manifest
--------------------------------------------

Add a line in your flatpak-builder manifest file to reference and include the build module that you created using req2flatpak.

For example, if the build module that you created using req2flatpak is called ``python3-packages.json``,
you can add it to the ``modules`` section of your flatpak-builder manifest as follows:

.. code-block:: yaml

   modules:
     - python3-packages.json
     - name: my-app
       buildsystem: simple
       # ...


5. Update when a new runtime is released
----------------------------------------

Repeat the above steps
when you update package dependencies
and when you app moves to a new version of the targeted runtime platform.


.. _cli-tips:

Tips
----

.. _cli-skip-packages:

Skipping packages
^^^^^^^^^^^^^^^^^

A common need is to skip packages that are already pre-installed in the target platform.
This should primarily be done in a pre-processing step
(as recommended and described in :ref:`specifying requirements <api-requirements>`)
because req2flatpak does not resolve or pin requirements.

Once you have your requirements ready
(i.e., fully resolved, pinned, and fitting to your target platform),
you may still want to skip specific packages or otherwise tweak req2flatpak's output.
You can can this in a pre-processing step as follows.

For example, to skip ``jinja2`` and ``markupsafe``
(this edits ``requirements.txt`` in place, so work on a copy if you want to keep the original):

.. literalinclude:: ../../tests/test_docs_cli.py
   :start-after: docs_cli_skip_start
   :end-before: docs_cli_skip_end
   :language: bash
   :dedent:

If you skip a package, then check whether you also want to skip its dependencies.


.. _cli-pip-options:

Passing additional options to pip
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

The generated build module runs ``pip3 install`` with a default set of options,
including ``--no-index``, ``--ignore-installed`` and ``--no-deps``.
That is, pip installs exactly the downloads listed in the build module.
Dependencies are not resolved by pip, because flatpak-builder builds are offline and
all (transitive) dependencies must be listed in the build module anyway.
Sometimes you need different options, for example to remove one of the defaults or to add another.
The commandline interface has no option for this,
but you can post-process the generated build module, for example with ``sed``:

.. literalinclude:: ../../tests/test_docs_cli.py
   :start-after: docs_cli_pip_options_start
   :end-before: docs_cli_pip_options_end
   :language: bash
   :dedent:


Documentation of Commandline Options
------------------------------------

req2flatpak's commandline interface supports the following options.

.. argparse::
   :ref: req2flatpak.cli_parser
   :prog: req2flatpak
   :nodescription:
