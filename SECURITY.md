# Security

## Supported versions

Fixes go into the latest release only.

## Reporting a vulnerability

Please do not open a public issue. Report it privately through GitHub: on the
repository's **Security** tab, choose **Report a vulnerability**. The aim is to reply
within a week and to credit you in the release notes if you would like that.

usir depends only on aset and does no input or output of its own, so the most likely
issues are crashes or excessive memory or CPU use on crafted input, such as numbers with
enormous numerators and denominators. A wrong distance returned with a guarantee, when
every end really was within the stated noise and that noise was below the noise limit,
is a bug worth reporting too.
