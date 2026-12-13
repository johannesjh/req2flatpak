req2flatpak
===========

Install your python package requirements in your flatpak app build.


Documentation
-------------

See
https://johannesjh.github.io/req2flatpak/

.. inclusion-marker-do-not-remove


Intended Use
------------

``req2flatpak`` is for programmers
who want to package a python application using flatpak.

req2flatpak takes fully resolved and pinned requirements as input, e.g., as ``requirements.txt`` file.
It lets you specify the flatpak target platform’s python version and architecture.
It outputs an automatically generated ``flatpak-builder`` build module.
The build module, if included into a flatpak-builder build manifest, will install the python packages using pip.


Getting Started
---------------

req2flatpak can be used in one of two ways,
either using its python interface (API)
or using its commandline interface (CLI).

- The python API is more flexible.
  It lets you modify the data and the behavior in each step, in a short script of your own.
  We recommend it because it is just as easy to get started, but provides more flexibility in the long term.
- The commandline interface (CLI) is deliberately simple.
  It covers the basic use case with only a few options,
  and it is all that many users need.

Both expect a ``requirements.txt`` file in which all requirements are resolved
and pinned to exact versions. Tools like ``uv pip compile`` can create it,
and req2flatpak's documentation gives hints how to do that for building a flatpak'ed app.


With the Python API
^^^^^^^^^^^^^^^^^^^

Once you have your requirements fully resolved and pinned,
you can start using req2flatpak via its python API as follows.
Write a script that calls req2flatpak,
which you can name, for example, ``build_module.py``:

.. code:: python
   :name: docs_readme_python

   #!/usr/bin/env -S uv run --script
   # /// script
   # dependencies = ["req2flatpak"]
   # ///
   import req2flatpak

   # 1. Read the pinned requirements.
   requirements = req2flatpak.RequirementsParser.parse_file("requirements.txt")

   # 2. Read the target platforms from the flatpak runtime, one per architecture.
   platforms = [
       req2flatpak.PlatformFactory.from_flatpak_runtime("org.gnome.Platform/x86_64/51"),
       req2flatpak.PlatformFactory.from_flatpak_runtime("org.gnome.Platform/aarch64/51"),
   ]

   # 3. Generate the flatpak-builder build module.
   releases = req2flatpak.PypiClient.get_releases(requirements)
   downloads = {
       req2flatpak.DownloadChooser.wheel_or_sdist(release, platform)
       for release in releases
       for platform in platforms
   }
   req2flatpak.FlatpakGenerator.write_build_module_as_json(
       "python3-packages.json", requirements, downloads
   )

.. docs_readme_python_end

Run your script with ``uv run build_module.py`` to generate a flatpak build module ``python3-packages.json`` for your app.
Done, you can now include ``python3-packages.json`` as a module of your flatpak-builder app build manifest.

With the Commandline Interface
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Once you have your requirements fully resolved and pinned,
you can start using req2flatpak via its commandline interface (CLI) as follows.
Record infos about the flatpak target platforms of your app, one per architecture.

.. code:: bash
   :name: docs_readme_cli_platform_info

   req2flatpak --platform-info org.gnome.Platform/x86_64/51 -o org.gnome.Platform-51-x86_64.platforminfo.json
   req2flatpak --platform-info org.gnome.Platform/aarch64/51 -o org.gnome.Platform-51-aarch64.platforminfo.json

.. docs_readme_cli_platform_info_end


Then generate the flatpak-builder build module for all platforms:

.. code:: bash
   :name: docs_readme_cli_generate

   req2flatpak -r requirements.txt \
     -t org.gnome.Platform-51-x86_64.platforminfo.json org.gnome.Platform-51-aarch64.platforminfo.json \
     -o python3-packages.json

.. docs_readme_cli_generate_end

Run the above command to generate a flatpak build module ``python3-packages.json`` for your app.
Done, you can now include ``python3-packages.json`` as a module of your flatpak-builder app build manifest.


Contributing
------------

req2flatpak is developed in an open-source, community-driven way, as a
voluntary effort in the authors’ free time.

All contributions are greatly appreciated… pull requests are welcome,
and so are bug reports and suggestions for improvement.
The documentation describes how to set up a development environment
and how to contribute back to req2flatpak.

License
-------

req2flatpak is MIT-licensed, see the ``COPYING`` file.
