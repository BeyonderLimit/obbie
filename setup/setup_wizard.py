"""Setup wizard (Milestone 2).

Programmatic flow used by tests and the `obbie setup` CLI command:

    wizard = SetupWizard()
    result = wizard.run(selected={"memory": True}, non_interactive=True)

Interactive mode asks for a build profile and feature toggles on the terminal.
User selections are preserved: an existing manifest is never silently
overwritten (overwrite must be explicit).
"""
from __future__ import annotations

from typing import Any

from setup.build_profiles import default_profiles
from setup.capability_engine import CapabilityEngine
from setup.configuration_generator import build_manifest, load_manifest, write_manifest
from setup.feature_registry import default_registry
from setup.hardware_profiler import HardwareProfiler

MANIFEST_PATH = "config/manifest.yaml"


class SetupWizard:
    def __init__(self, manifest_path: str | None = None):
        self.manifest_path = manifest_path or MANIFEST_PATH
        self.registry = default_registry()
        self.profiles = default_profiles()
        self.engine = CapabilityEngine(default_registry())

    def run(
        self,
        selected: dict[str, bool] | None = None,
        profile: str | None = None,
        non_interactive: bool = False,
        overwrite: bool = False,
    ) -> dict[str, Any]:
        report = HardwareProfiler().profile()
        assessments = self.engine.assess_all(report)
        recommended = self.engine.recommend_profile(report)
        previous = load_manifest(self.manifest_path)

        # Start from the previous user selections, if any; otherwise the
        # recommended build profile's feature set.
        desired: dict[str, bool] = dict(previous.get("desired_features", {})) if previous else dict(
            self.profiles.get(recommended, self.profiles["minimal"]).features
        )
        for name, feature in self.registry.items():
            if name not in desired:
                desired[name] = bool(feature.required)
        if profile is None:
            profile = (previous or {}).get("system", {}).get("profile", recommended)
        if selected:
            desired.update(selected)

        if not non_interactive:
            desired = self._interactive_loop(report, recommended, desired)

        manifest = build_manifest(report, desired, assessments, profile)
        manifest_path = write_manifest(manifest, self.manifest_path, overwrite=overwrite)
        return {
            "report": report,
            "assessments": assessments,
            "recommended_profile": recommended,
            "profile": profile,
            "manifest": manifest,
            "manifest_path": str(manifest_path),
            "preserved_previous": previous is not None and not overwrite,
        }

    def _interactive_loop(self, report, recommended, desired) -> dict[str, bool]:
        print("\nObbie Setup Wizard")
        print(f"Detected: {report['architecture']}, "
              f"{(report['memory'] or {}).get('total_mb', '?')} MB RAM, "
              f"profile recommendation: {recommended}")
        assessments = self.engine.assess_all(report)
        print("\nAvailable features:")
        for a in assessments:
            state = a["state"]
            mark = "[x]" if desired.get(a["name"]) else "[ ]"
            note = f" ({a['reason']})" if state != "supported" else ""
            print(f"  {mark} {a['name']:<20} {state:<20}{note}")
        answer = input("Toggle features by name (comma-separated), or press Enter: ").strip()
        if answer:
            for name in [n.strip() for n in answer.split(",") if n.strip()]:
                if name in desired:
                    desired[name] = not desired[name]
                else:
                    print(f"  unknown feature: {name}")
        return desired
