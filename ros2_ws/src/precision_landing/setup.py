from setuptools import setup


package_name = "precision_landing"

setup(
    name=package_name,
    version="0.1.0",
    packages=[package_name],
    data_files=[
        ("share/ament_index/resource_index/packages", [f"resource/{package_name}"]),
        (f"share/{package_name}", ["package.xml"]),
        (f"share/{package_name}/launch", ["launch/precision_landing.launch.py"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="Project Maintainer",
    maintainer_email="maintainer@example.com",
    description="ROS 2 scaffold for fiducial precision landing prototype.",
    license="MIT",
    entry_points={
        "console_scripts": [
            "camera_node = precision_landing.camera_node:main",
            "fiducial_detector_node = precision_landing.fiducial_detector_node:main",
            "landing_controller_node = precision_landing.landing_controller_node:main",
            "logger_node = precision_landing.logger_node:main",
        ],
    },
)

