{
  description = "Hugo website development environment";

  inputs = {
    nixpkgs.url = "github:nixos/nixpkgs/e158d9ed9b51c98974c5e66e1ba1c9e0255fecaa";
    skills.url = "github:mich-murphy/skills/80a99886cb511e73741d576b12b6256df31e6c41";
  };

  outputs = {
    nixpkgs,
    skills,
    ...
  }: let
    systems = ["x86_64-linux" "aarch64-linux" "aarch64-darwin"];
    forAllSystems = f: nixpkgs.lib.genAttrs systems (system: f system nixpkgs.legacyPackages.${system});
  in {
    devShells = forAllSystems (system: pkgs: let
      buildTools = [
        pkgs.hugo
        pkgs.oxipng
      ];

      lintTools = [
        pkgs.shellcheck
        pkgs.shfmt
        pkgs.ruff
        pkgs.biome
        pkgs.actionlint
        pkgs.zizmor
        pkgs.lychee
        pkgs.nodejs
        skills.packages.${system}.vale
      ];
    in {
      default = pkgs.mkShellNoCC {
        packages =
          buildTools
          ++ [(pkgs.python3.withPackages (p: [p.fonttools p.brotli]))]
          ++ lintTools;
      };

      ci = pkgs.mkShellNoCC {
        packages = buildTools ++ lintTools;
      };
    });

    formatter = forAllSystems (_system: pkgs: pkgs.alejandra);
  };
}
