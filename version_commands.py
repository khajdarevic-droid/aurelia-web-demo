"""Read-only, human-executed OS/network/hypervisor version verification guidance.

No remote command execution, credentials, endpoint connectivity or collection of outputs.
Content is static; vendor command syntax should be checked against device OS/release.
"""
from __future__ import annotations

# (command, what it shows). Link(s) are provided for vendor validation.
COMMAND_GUIDES = {
    "Windows Server": ("Windows PowerShell on the target server", [
        ("Get-ComputerInfo | Select-Object WindowsProductName, WindowsVersion, OsVersion, OsBuildNumber", "Windows edition, version and build"),
        ("Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber", "OS caption and build"),
    ], "https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/get-computerinfo"),
    "Windows": ("Windows PowerShell on the target computer", [
        ("Get-ComputerInfo | Select-Object WindowsProductName, WindowsVersion, OsVersion, OsBuildNumber", "Product, release and build"),
        ("Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber", "OS version and build"),
    ], "https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/get-computerinfo"),
    "Ubuntu": ("Shell on the Linux host", [
        ("cat /etc/os-release", "Distribution and release"), ("uname -r", "Running kernel release"),
    ], "https://ubuntu.com/about/release-cycle"),
    "Red Hat Enterprise Linux": ("Shell on the Linux host", [
        ("cat /etc/redhat-release", "RHEL release"), ("uname -r", "Running kernel release"),
    ], "https://access.redhat.com/support/policy/updates/errata"),
    "Debian": ("Shell on the Linux host", [
        ("cat /etc/os-release", "Distribution and release"), ("uname -r", "Running kernel release"),
    ], "https://www.debian.org/releases/"),
    "IBM AIX": ("AIX shell (authorized account)", [
        ("oslevel -s", "AIX technology level and service pack"),
        ("oslevel -r", "AIX technology level"),
        ("lslpp -L bos.rte", "Installed base operating-system fileset level"),
    ], "https://www.ibm.com/docs/en/aix/7.1.0?topic=o-oslevel-command"),
    "IBM PowerVM / VIOS": ("VIOS command line (padmin account)", [
        ("ioslevel", "VIOS release and fix level"),
    ], "https://www.ibm.com/support/pages/virtual-io-server-vios-maintenance-strategy"),
    "Oracle Solaris": ("Solaris shell", [
        ("cat /etc/release", "Solaris release and architecture"),
        ("uname -r", "Kernel / SunOS release"),
        ("pkg list entire", "Solaris 11 package/SRU level (if available)"),
    ], "https://docs.oracle.com/en/database/oracle/oracle-database/19/cwsol/verifying-operating-system-version-on-oracle-solaris.html"),
    "Oracle Linux": ("Linux shell on the host", [
        ("cat /etc/oracle-release", "Oracle Linux release"),
        ("uname -r", "Running kernel release"),
    ], "https://docs.oracle.com/en/database/oracle/oracle-database/19/lacli/checking-kernel-and-package-requirements-for-linux.html"),
    "Oracle VM Server": ("Oracle VM Server shell (authorized administrator)", [
        ("cat /etc/oracle-release", "Underlying Oracle VM Server OS release, if present"),
        ("uname -r", "Running kernel release (not sufficient to identify product support)"),
    ], "https://www.oracle.com/support/lifetime-support/"),
    "Oracle VM VirtualBox": ("Command Prompt / terminal on the host with VirtualBox installed", [
        ("VBoxManage --version", "Installed VirtualBox release/build"),
    ], "https://www.virtualbox.org/manual/ch08.html"),
    "Cisco IOS": ("Cisco device privileged EXEC CLI (authorized read access)", [
        ("show version", "IOS release, image, hardware model and uptime"),
    ], "https://www.cisco.com/c/en/us/support/docs/ios-nx-os-software/ios-software-releases-12-2-mainline/13012-showversion.html"),
    "Cisco IOS XE": ("Cisco IOS XE device EXEC CLI", [
        ("show version", "IOS XE version, image and platform model"),
    ], "https://www.cisco.com/c/en/us/products/ios-nx-os-software/ios-xe/index.html"),
    "Cisco NX-OS": ("Cisco Nexus switch NX-OS CLI", [
        ("show version", "NX-OS image, release and switch model"),
    ], "https://www.cisco.com/c/en/us/products/ios-nx-os-software/nx-os/index.html"),
    "Cisco ASA": ("Cisco ASA CLI", [
        ("show version", "ASA software version and hardware"),
    ], "https://www.cisco.com/c/en/us/products/security/asa-firepower-services/index.html"),
    "Juniper Junos OS": ("Junos operational-mode CLI (not configuration mode)", [
        ("show version", "Junos version and installed packages"),
        ("show version brief", "Brief device software version"),
    ], "https://www.juniper.net/documentation/us/en/software/junos/cli-reference/topics/ref/command/show-version.html"),
    "Juniper Junos OS Evolved": ("Junos Evolved operational-mode CLI", [
        ("show version", "Junos Evolved installed release; verify device-family support"),
    ], "https://www.juniper.net/documentation/us/en/software/junos/cli-reference/topics/ref/command/show-version.html"),
    "VMware ESXi": ("ESXi host shell (authorized administrator)", [
        ("esxcli system version get", "ESXi product, version and build"),
        ("vmware -vl", "ESXi version and build summary"),
    ], "https://knowledge.broadcom.com/external/article/451519"),
    "VMware vSphere": ("ESXi host shell / vSphere Client (for managed infrastructure)", [
        ("esxcli system version get", "ESXi host version/build; vCenter Server version must be checked separately in its UI"),
    ], "https://knowledge.broadcom.com/external/article/451519"),
    "Microsoft Hyper-V": ("Windows PowerShell on the Hyper-V host", [
        ("Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber", "Underlying Windows/Hyper-V host OS build"),
        ("Get-WindowsFeature -Name Hyper-V", "Hyper-V role installation status (Windows Server only; requires ServerManager)"),
    ], "https://learn.microsoft.com/en-us/powershell/module/servermanager/get-windowsfeature"),
    "Proxmox VE": ("Proxmox VE host shell", [
        ("pveversion", "PVE version and running kernel"),
        ("pveversion -v", "Installed Proxmox package versions"),
    ], "https://pve.proxmox.com/pve-docs/pveversion.1.html"),
    "Red Hat Virtualization": ("RHV hypervisor host shell", [
        ("cat /etc/os-release", "Underlying OS distribution/release"),
        ("rpm -q vdsm", "VDSM package version where installed; not full RHV platform release"),
    ], "https://access.redhat.com/support/policy/updates/errata"),
    "Nutanix AHV": ("Nutanix AHV host shell (authorized access)", [
        ("cat /etc/os-release", "Host Linux OS release; not an AHV/AOS support determination"),
        ("uname -r", "Running AHV host kernel"),
    ], "https://portal.nutanix.com/"),
    "Citrix Hypervisor / XenServer": ("XenServer/XCP-ng hypervisor host shell", [
        ("cat /etc/xensource-inventory", "XenServer or XCP-ng product release/build identifiers, when available"),
        ("xe host-list params=software-version", "Reported hypervisor software versions (if xe CLI is available)"),
    ], "https://www.xenserver.com/"),
    "KVM / QEMU": ("Linux hypervisor host shell", [
        ("qemu-system-x86_64 --version", "QEMU executable version (if installed on PATH)"),
        ("uname -r", "Host kernel version (KVM is a kernel facility)"),
    ], "https://www.qemu.org/docs/master/"),
    "XCP-ng": ("XCP-ng hypervisor host shell", [
        ("cat /etc/xensource-inventory", "Installed XCP-ng release/build when available"),
        ("xe host-list params=software-version", "Hypervisor host software version details"),
    ], "https://docs.xcp-ng.org/"),
}


def _infer_guide(product: str, vendor: str = ""):
    """For user-added products, use family hints but do not invent commands."""
    p = (product or "").lower()
    if "vios" in p or "power virtual i/o" in p:
        return "IBM PowerVM / VIOS"
    if "aix" in p:
        return "IBM AIX"
    if "solaris" in p:
        return "Oracle Solaris"
    if "virtualbox" in p:
        return "Oracle VM VirtualBox"
    if "esxi" in p:
        return "VMware ESXi"
    if "junos" in p:
        return "Juniper Junos OS"
    if "ios xe" in p or "ios-xe" in p:
        return "Cisco IOS XE"
    if "nx-os" in p:
        return "Cisco NX-OS"
    if "hyper-v" in p:
        return "Microsoft Hyper-V"
    if "proxmox" in p:
        return "Proxmox VE"
    if "ubuntu" in p:
        return "Ubuntu"
    if "debian" in p:
        return "Debian"
    if "red hat" in p or "rhel" in p:
        return "Red Hat Enterprise Linux"
    if "oracle linux" in p:
        return "Oracle Linux"
    if "windows server" in p:
        return "Windows Server"
    if "windows" in p:
        return "Windows"
    if "xcp-ng" in p:
        return "XCP-ng"
    if "qemu" in p or "kvm" in p:
        return "KVM / QEMU"
    return ""


def version_guide(product: str, vendor: str = "") -> dict:
    """Returns static guidance; never executes remote/local system commands."""
    name = product if product in COMMAND_GUIDES else _infer_guide(product, vendor)
    if name:
        where, commands, url = COMMAND_GUIDES[name]
        return {"family": name, "where": where,
                "commands": list(commands), "source": url, "generic": name != product}
    return {"family": "Unknown platform", "where": "Consult the vendor's official documentation",
            "commands": [], "source": "", "generic": True}
