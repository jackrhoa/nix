{ config, lib, pkgs, ... }:
let
  statusline = pkgs.rustPlatform.buildRustPackage {
    pname = "claude-statusline";
    version = "0.1.0";
    src = ./claude/statusline;
    cargoLock.lockFile = ./claude/statusline/Cargo.lock;
    env = {
      JJ_BIN = lib.getExe config.programs.jujutsu.package;
      GIT_BIN = lib.getExe pkgs.git;
    };
    meta.mainProgram = "claude-statusline";
  };
in
{
  home.activation.verifyClaudeInstalled = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    if [ ! -x "$HOME/.local/bin/claude" ]; then
      run bash -c "curl -fsSL https://claude.ai/install.sh | bash" \
        || echo "claude code install failed, skipping"
    fi
  '';
  home.extraActivationPath = [ pkgs.curl ] ++ lib.optional pkgs.stdenv.hostPlatform.isDarwin pkgs.perl;

  home.file.".claude/statusline.sh".source = lib.getExe statusline;

  home.sessionVariables.CLAUDE_CODE_SHELL = "${pkgs.bashInteractive}/bin/bash";
}
