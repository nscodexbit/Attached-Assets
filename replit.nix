{pkgs}: {
  deps = [
    pkgs.dbus
    pkgs.at-spi2-core
    pkgs.at-spi2-atk
    pkgs.alsa-lib
    pkgs.cairo
    pkgs.pango
    pkgs.xorg.libXtst
    pkgs.xorg.libXi
    pkgs.xorg.libXcursor
    pkgs.xorg.libX11
    pkgs.expat
    pkgs.mesa
    pkgs.xorg.libXfixes
    pkgs.xorg.libxcb
    pkgs.xorg.libXrandr
    pkgs.xorg.libXext
    pkgs.xorg.libXdamage
    pkgs.xorg.libXcomposite
    pkgs.libdrm
    pkgs.cups
    pkgs.atk
    pkgs.nspr
    pkgs.nss
    pkgs.chromium
  ];
}
