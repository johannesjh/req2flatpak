Python API
==========

You can use req2flatpak's python api to write a custom python script that makes use of req2flatpak's functionality.
This lets you programmatically tweak and tune the behavior as needed.


Example
-------

You can use the following code as an example to get started with your script.
The code demonstrates how to generate a flatpak-builder build module
in order to install python packages on a specific flatpak target platform.

.. literalinclude:: ../../tests/test_docs_api.py
   :start-after: docs_getting_started_start
   :end-before: docs_getting_started_end
   :prepend: #!/usr/bin/env -S uv run --script
   :language: python
   :dedent:

The code starts with a header that declares req2flatpak as a dependency,
so that you can run the script with ``uv run``, which installs req2flatpak automatically.
It imports req2flatpak.
It then uses req2flatpak to generate a build module in five steps:

#. read the requirements, i.e., what python packages need to be installed,
#. define the target platforms,
#. query PyPI about available downloads,
#. choose downloads that are compatible with the target platforms,
#. generate the flatpak-builder build module and save it to a file.

If you then include the resulting build module in a flatpak build,
the module will install the required packages.


Using the python API has the benefit that you can modify and tweak the behavior in a very flexible way.
E.g., in each step in the above script, you could modify or tweak the data and/or invocations.
For further details, see section :ref:`Customization`
and the sections below.

The following sections explain in detail how you can use req2flatpak's python api in your custom script.
For further inspiration you can also have a look at how req2flatpak's ``main`` function is implemented.



.. _Customization:

Detailed Example with Customization Options
-------------------------------------------

Using req2flatpak's Python API gives many options for customization.
In your script, you have all the freedom in the world to modify each step as you see fit.

For example:

.. literalinclude:: ../../tests/test_docs_api.py
   :start-after: docs_customization_start
   :end-before: docs_customization_end
   :language: python
   :dedent:



.. currentmodule:: req2flatpak

.. _api-requirements:

Reading Requirements
--------------------

This section explains how you can read and use requirements in req2flatpak.
Important note:
req2flatpak does not resolve or pin dependencies.
Instead it expects fully resolved and pinned requirements.
See :ref:`specifying-requirements` for what that means and how to create them.


Requirements
^^^^^^^^^^^^

Requirements are represented in req2flatpak as a dataclass, as follows:

.. autoclass:: Requirement
   :members:
   :undoc-members:


RequirementsParser
^^^^^^^^^^^^^^^^^^

There are many options for how to create a requirement object in your code.
One option is to use methods from req2flatpak's ``RequirementsParser`` class,
as in the following example:

.. literalinclude:: ../../tests/test_docs_api.py
   :start-after: docs_requirements_parser_start
   :end-before: docs_requirements_parser_end
   :language: python
   :dedent:


Documentation of all methods provided by the ``RequirementsParser`` class:

.. autoclass:: RequirementsParser
   :members:


It is important to note that req2flatpak's ``RequirementsParser`` expects all package versions to be fully specified.
For example, it will not accept a package version specification such as ``requests >= 2.0``.
Instead, it expects all versions to be pinned using the ``==`` operator, such as, e.g., ``requests == 2.0``.
Otherwise, it raises an error.


.. _api-tweak-requirements:

Refining or tweaking requirements
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

There are several reasons why you may want req2flatpak to skip a package.
For example, the flatpak runtime or the base app already provides it,
or you want install it in another way, or you do not need it in your flatpak.

In your script, you are free to modify the list of packages as you wish,
as shown in the following example.

.. literalinclude:: ../../tests/test_docs_api.py
   :start-after: docs_skip_start
   :end-before: docs_skip_end
   :language: python
   :dedent:


.. _api-skip-packages:

Skipping packages that the runtime already provides
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

A common need is to skip packages that are already pre-installed in the target platform.
This should primarily be done in a pre-processing step
(as recommended and described in :ref:`specifying requirements <api-requirements>`)
because req2flatpak does not resolve or pin requirements.

Once you have your requirements ready
(i.e., fully resolved, pinned, and fitting to your target platform),
you can tweak them in your script as you wish or need for your specific app build.
You can find helper methods in req2flatpak's :class:`RequirementsFilter` class for that purpose:

.. autoclass:: RequirementsFilter
   :members:

For example, you can use the :class:`RequirementsFilter` class
to omit requirements that come pre-installed in the platform as follows:

.. literalinclude:: ../../tests/test_docs_api.py
   :start-after: docs_flatpak_runtime_start
   :end-before: docs_flatpak_runtime_end
   :language: python
   :dedent:



Specifying Target Platforms
---------------------------

A target platform describes everything that pip (or req2flatpak) needs to know
when choosing package downloads to install on this platform.

Platforms
^^^^^^^^^

Target platforms are represented in req2flatpak as a dataclass, as follows.

.. currentmodule:: req2flatpak

.. autoclass:: Platform
   :members:
   :undoc-members:

You can create platform objects any way you wish in your script.
The :class:`PlatformFactory` class provides some methods to help you with that.



PlatformFactory
^^^^^^^^^^^^^^^

The PlatformFactory provides methods for creating platform objects.

For example:

.. literalinclude:: ../../tests/test_docs_api.py
   :start-after: docs_platform_factory_start
   :end-before: docs_platform_factory_end
   :language: python
   :dedent:


.. _api-choose-target-platform:

There are three ways to specify a target platform with the ``PlatformFactory``.
From a platform string, from a flatpak runtime, and from a platform info file.

**1. From a platform string.**
The quickest way is a platform string in the format ``<python version>-<architecture>``,
for example ``cp314-x86_64`` or ``cp314-aarch64``.
Such a platform is an approximation:
req2flatpak estimates the wheel tags that the system platform will likely support.
For example:

.. literalinclude:: ../../tests/test_docs_api.py
   :start-after: docs_platforms_start
   :end-before: docs_platforms_end
   :language: python
   :dedent:


**2. From a flatpak runtime.**
For more precise platform infos, it is better to read them straight from the platform that you are targeting.
This is done using the :meth:`PlatformFactory.from_flatpak_runtime` method.

The installatation prerequisites are:

- The flatpak runtime platform must be installed on your machine (because req2flatpak will run a small probe inside the runtime platform)
- If you want to read info from another architecture, you will need to have quemu installed.

For example:

.. literalinclude:: ../../tests/test_docs_api.py
   :start-after: docs_flatpak_runtime_start
   :end-before: docs_flatpak_runtime_end
   :language: python
   :dedent:


**3. From a platform info file.**
A platform that was previously read from a flatpak runtime platform
and that was then saved to a file can be read and reused.
For example:

.. literalinclude:: ../../tests/test_docs_api.py
   :start-after: docs_platform_info_start
   :end-before: docs_platform_info_end
   :language: python
   :dedent:

Recommendation:
For reproducible and exact build results, read the platform from the runtime once,
save it to a platform info file, and use this file as target platform.
Use a platform string if you only want to try something out quickly.


Documentation of all the methods provided by the ``PlatformFactory`` class:

.. autoclass:: PlatformFactory
   :members:

.. autoexception:: PlatformProbeError


Querying Package Indices for Available Releases
-----------------------------------------------

A release describes what is offered by package index (or multiple indices) for a given package requirement.

Release
^^^^^^^

Releases are represented in req2flatpak as a dataclass, as follows:

.. autoclass:: Release
   :members:
   :undoc-members:

In other words, a release object combines the name and version of a required package
with a list of available downloads.
You can create release objects in your code as you wish,
or you can use req2flatpak's ``PypiClient`` for this purpose.

PypiClient
^^^^^^^^^^

The ``PypiClient`` class lets you query the "PyPI" python package index about available releases.
For example:

.. literalinclude:: ../../tests/test_docs_api.py
   :start-after: docs_pypi_client1_start
   :end-before: docs_pypi_client1_end
   :language: python
   :dedent:


Documentation of all methods provided by the ``PypiClient`` class:

.. autoclass:: PypiClient
   :members:

**Caching.**
PypiClient caches responses to reduce traffic when querying PyPI.
By default, a simple ``dict`` is used as an in-memory cache.
To improve caching, you can use a persistent cache as follows:

.. literalinclude:: ../../tests/test_docs_api.py
   :start-after: docs_pypi_client2_start
   :end-before: docs_pypi_client2_end
   :language: python
   :dedent:

The above code instantiates a persistent ``shelve.Shelf`` cache using ``pypi_cache.tmp`` as filename.
The code then configures the PypiClient class to use the shelf for caching,
and then uses the cache when querying PyPI.

Clients for other package indices instead of PyPI are not included in req2flatpak.
You are free, of course, to implement your own clients for additional package indices in your own script.


Choosing Compatible Downloads
-----------------------------

req2flatpak provides methods for choosing the best compatible download for a given target platform.

Background Information
^^^^^^^^^^^^^^^^^^^^^^

Choosing compatible downloads is important because, generally speaking,
only a subset of downloads are compatible with a given target platform.
For example, a release may contain wheels for older python interpreters
or different system architectures.

In python packaging, the compatibility requirements of any download
are encoded in the filename as a set of "tags", as explained, for example,
in `pypa's packaging documentation about tags <https://packaging.pypa.io/en/latest/tags.html>`__.
A download is compatible with a target platform if (at least) one of the
package tags equals one of the target platform's system tags.

Choosing the "best" compatible download is important because multiple downloads may be compatible,
but only one download is needed for installing a package.
Pip's algorithm for choosing the best download uses ranked platform tags;
the best download is the one that matches the highest-ranked platform tag.

Multiple implementations exist in related work for choosing the best compatible download:

- Pip's internal behavior is the official reference implementation,
  but pip recommends against accessing internal pip apis from outside packages,
  which makes it difficult to re-use the implementation.
- Pyodide's implementation of its
  `find_matching_wheels <https://github.com/pyodide/pyodide/blob/97cd5bdc1cf62f4e5e44a305a7682d92b556a1e0/pyodide-build/pyodide_build/common.py#L74>`_
  function is easy to understand and can serve for inspiration.
- req2flatpak includes its own implementation in the ``DownloadChooser`` class.


DownloadChooser
^^^^^^^^^^^^^^^

The ``DownloadChooser`` class provides the following methods
for filtering compatible downloads and for choosing the "best" download.
For example:

.. literalinclude:: ../../tests/test_docs_api.py
   :start-after: docs_download_chooser_start
   :end-before: docs_download_chooser_end
   :language: python
   :dedent:


.. _api-source-packages:

**Preferring source packages.**
By default, req2flatpak prefers wheels (prebuilt binary packages) and uses a source package (sdist) only if no suitable wheel exists.
To prefer source packages, choose downloads with ``sdist_or_wheel`` instead of ``wheel_or_sdist``:

.. literalinclude:: ../../tests/test_docs_api.py
   :start-after: docs_sdist_start
   :end-before: docs_sdist_end
   :language: python
   :dedent:

Things to keep in mind:

- ``sdist_or_wheel`` falls back to a wheel if a release has no source package.
  Use ``DownloadChooser.sdist`` if you never want a wheel.
  It returns ``None`` if a release has no source package.
- The generated pip command uses ``--no-index`` and ``--no-build-isolation``.
  Packages built from source therefore find their build dependencies
  (for example ``setuptools``, ``wheel`` or ``cython``) only if these are installed already
  or if you add them to your requirements.
- A source package is not specific to an architecture,
  so the same download is used for all target platforms.

.. _api-custom-chooser:

**Preferring source packages, except for some packages.**
Some packages are difficult to build from source, for example packages with compiled extensions
that need a compiler, system libraries or a long build time.
You may want source packages for most packages, but binary wheels for these few.

A download chooser is simply a function that takes a release and a platform and returns one download of this release.
You can write your own function with any logic that you need, and use it instead of ``DownloadChooser.sdist_or_wheel``.
Your function can also call the ``DownloadChooser`` methods.
The following example prefers source packages, except for the packages that are listed in ``install_as_wheel``:

.. literalinclude:: ../../tests/test_docs_api.py
   :start-after: docs_custom_chooser_start
   :end-before: docs_custom_chooser_end
   :language: python
   :dedent:

For more complex rules, ``DownloadChooser.downloads(release, platform)`` yields all downloads that are compatible with the platform,
in the order of preference, and you can pick from them as you wish, for example by looking at a download's ``filename``.


Documentation of all methods provided by the ``DownloadChooser`` class:

.. autoclass:: DownloadChooser
   :members:
   :member-order: bysource


Generating a Build Module for flatpak-builder
---------------------------------------------

The output of req2flatpak is a build module,
intended to be processed by ``flatpak-builder``
as part of a build manifest.

flatpak-builder creates flatpak packages by processing build manifests.
A manifest can consist of multiple build modules.
Each module adds to the things to be included in the resulting flatpak package.
The build modules generated by req2flatpak are no different;
when processed by flatpak-builder, they install required python packages
to include them into the flatpak package.


FlatpakGenerator
^^^^^^^^^^^^^^^^

req2flatpak's ``FlatpakGenerator`` class provides methods for generating a build module
that will instruct flatpak-builder to install the required python packages.

Example usage:

.. literalinclude:: ../../tests/test_docs_api.py
   :start-after: docs_flatpak_generator_start
   :end-before: docs_flatpak_generator_end
   :language: python
   :dedent:


To save a build module to a file, use ``write_build_module_as_json``
(as in the example at the top of this page)
or ``write_build_module_as_yaml``, which needs the optional ``pyyaml`` package.
The methods ``build_module_as_str`` and ``build_module_as_yaml_str`` return the text instead.


.. _api-pip-options:

**Passing additional options to pip.**
The generated build module runs ``pip3 install`` with a default set of options,
including ``--no-index``, ``--ignore-installed`` and ``--no-deps``.
That is, pip installs exactly the downloads listed in the build module.
Dependencies are not resolved by pip, because flatpak-builder builds are offline and
all (transitive) dependencies must be listed in the build module anyway.
This relies on requirements being fully resolved and pinned, see :doc:`requirements`.
Sometimes you need different options, for example to remove one of the defaults or to add another.
To change the command for one call, modify the ``pip_install_template`` and pass it as an argument:

.. literalinclude:: ../../tests/test_docs_api.py
   :start-after: docs_pip_options_start
   :end-before: docs_pip_options_end
   :language: python
   :dedent:

To change the default for all calls,
override ``default_pip_install_template`` in a subclass of ``FlatpakGenerator``, or assign a new value to it.
Passing the template as an argument is clearer if you generate only one build module.


Documentation of all methods provided by the ``FlatpakGenerator`` class:

.. autoclass:: FlatpakGenerator
   :members:

