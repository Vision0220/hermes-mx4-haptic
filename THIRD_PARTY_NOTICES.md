# Third-party notices

This plugin vendors the Windows CPython 3.11 x64 binary extension from
`hidapi 0.15.0` (`cython-hidapi`,
https://github.com/trezor/cython-hidapi) and elects its BSD-style license
option.

Reviewed PyPI artifact:

- Wheel: `hidapi-0.15.0-cp311-cp311-win_amd64.whl`
- Wheel SHA-256: `c5f7ee9ce8e3373fdb7002497f16bc652d9d4acf20c91275877f55165caf6f0c`
- Bundled extension: `dashboard/vendor/hid.cp311-win_amd64.pyd`
- Extension SHA-256: `4b7642e5e5d9fd56a8a377a7f58cfa362710eeeee64995ea542a2fb6bbe22b82`

Protocol documentation was cross-checked against OpenLogi's reverse-engineered
`0x19B0 hapticFeedback` reference. No OpenLogi source code or binary is bundled
in this repository.

Copyright (c) 2011, Gary Bishop
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

* Redistributions of source code must retain the above copyright notice,
  this list of conditions and the following disclaimer.
* Redistributions in binary form must reproduce the above copyright notice,
  this list of conditions and the following disclaimer in the documentation
  and/or other materials provided with the distribution.
* Neither the name of Signal 11 Software nor the names of its contributors may
  be used to endorse or promote products derived from this software without
  specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE
LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
POSSIBILITY OF SUCH DAMAGE.
