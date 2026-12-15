"""Offline candidate for the next disposable bootstrap. No launch or preference edits."""
from pathlib import Path

KEY = 'SafeModeAllowedlistPaths'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def empty_allowlist(cmds):
    """Read on Maya's main thread. Unknown or non-empty values stop admission."""
    exists = cmds.optionVar(exists=KEY)
    require(type(exists) in (bool, int) and exists in (0, 1), 'TRUST_QUERY_UNKNOWN')
    if exists:
        size = cmds.optionVar(arraySize=KEY)
        require(type(size) is int and size == 0, 'TRUST_DIRECTORY_OR_UNKNOWN')
        require(cmds.optionVar(query=KEY) in (None, [], ()), 'TRUST_VALUE_UNKNOWN')


def saved_state(profile):
    """Recognize only the observed Maya 2026 empty-array form. Never evaluate MEL."""
    prefs = Path(profile) / '2026/prefs/userPrefs.mel'
    lines = [line.strip() for line in prefs.read_bytes().splitlines() if KEY.encode() in line]
    if lines == [b'-sa "SafeModeAllowedlistPaths"']:
        return 'EMPTY'
    if any(line.startswith(b'-sva "SafeModeAllowedlistPaths" ') for line in lines):
        return 'NONEMPTY'
    return 'UNKNOWN'


def require_closed_profile(profile):
    require(saved_state(profile) == 'EMPTY', 'TRUST_AT_EXIT_OR_UNKNOWN')


def guarded_host(base):
    """Use only with the pinned HostB11Mcp. Original setup and all IK checks remain in force."""
    class GuardedHost(base):
        def setup_plugin(self, cmds):
            empty_allowlist(cmds)
            self.log('trust_empty', stage='before_plugin')
            super().setup_plugin(cmds)
            empty_allowlist(cmds)
            self.log('trust_empty', stage='after_plugin')
            self._trust_cmds = cmds

        def setup(self):
            super().setup()
            require(self.phase == 'ORIGINAL_IDLE' and self.cfg['v1_mode'] == 'v1-session'
                    and self.deadline == self.started + 45, 'STARTUP_CONTRACT')
            # Candidate only. Keep the 90 s UI ceiling and all post-admission budgets.
            self.deadline = self.started + 60
            self.log('fixture_wait_budget', seconds=60)

        def configure_host(self, *args, **kwargs):
            empty_allowlist(self._trust_cmds)
            self.log('trust_empty', stage='before_service')
            self._trust_service_checked = True
            return super().configure_host(*args, **kwargs)

        def publish_grant(self, client):
            # The owner worker must never call Maya APIs. Fail if the main-thread
            # check before service publication did not complete.
            require(getattr(self, '_trust_service_checked', False), 'TRUST_UNPROVEN')
            return super().publish_grant(client)

    return GuardedHost
