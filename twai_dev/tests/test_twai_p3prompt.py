"""test_twai_p3prompt.py - SYSMAP P3: the numbers Claude's prompt files repeat from engine constants are filled in
when the system prompt is built (twai_promptnum). Snapshot part: every system prompt of twai_startplan.build_system_prompt
(all levels, all battle kinds and sides, group prompt on and off) and of the two CLI builders (twai_general,
twai_general2) must be byte identical to the prompts before P3 (sha256 below). Start: python twai_dev\\tests\\test_twai_p3prompt.py"""
import _twaipath  # noqa: F401,E402  (twai_mod\\code, the tests folder and twai_dev\\tools on sys.path)
import hashlib
import os

import twai_startplan as SP
import twai_grouporder as GO

HERE = os.path.dirname(os.path.abspath(SP.__file__))
LEVELS = ["easy", "normal", "hard", "bogus"]
BATTLES = {
    "none": None, "empty": {}, "field": {"kind": "field"}, "ambush": {"kind": "ambush"}, "settlement": {"kind": "settlement"},
    "naval": {"kind": "naval"}, "siege_def": {"kind": "siege", "ai": "defender"}, "siege_att": {"kind": "siege", "ai": "attacker"},
    "siege": {"kind": "siege"}, "village": {"kind": "siege", "ai": "defender", "battle_type": "settlement_unfortified"},
    "fort_def": {"kind": "field", "fort": "defender"}, "fort_att": {"kind": "field", "fort": "attacker"},
    "field_def": {"kind": "field", "ai": "defender"}, "field_att": {"kind": "field", "ai": "attacker"},
}


def build_all():
    out = {}
    saved = GO.ADV7_ON
    try:
        for grp in (True, False):
            GO.ADV7_ON = grp
            for lv in LEVELS:
                for name, b in BATTLES.items():
                    text, files = SP.build_system_prompt(lv, None if b is None else dict(b), HERE)
                    out["sp/%s/%s/%s" % ("grp" if grp else "nogrp", lv, name)] = text + "|" + ",".join(files)
    finally:
        GO.ADV7_ON = saved
    import twai_general as G
    import twai_general2 as G2
    for lv in ("easy", "normal", "hard"):
        out["cli/general/" + lv] = G.build_system_prompt(lv, os.path.join(HERE, "rules.md"), os.path.join(HERE, "strategy.md"))
        out["cli/general2/" + lv] = G2.build_system_prompt(lv, os.path.join(HERE, "rules.md"), os.path.join(HERE, "strategy.md"))
    return out


def digest(texts):
    return hashlib.sha256("\n".join("%s=%s" % (k, hashlib.sha256(texts[k].encode("utf-8")).hexdigest()) for k in sorted(texts)).encode("utf-8")).hexdigest()


EXPECT = {
    "cli/general/easy": "404b3bcffbc93e56ecbf9dc4929e45d9cc9248533295af2e62b78ee4e5d1ce58",
    "cli/general/hard": "ffc5597d713690edf6b3b978dc54e6f730327d6c6f6a76183f3e3223b0ecc7f7",
    "cli/general/normal": "0265b7107caf028f41dddea36c957c622d8c01c9bc2affa2acdf45b351070e42",
    "cli/general2/easy": "14ec2692d0079ed9f782d729aef41298d4e2d91b18982c0be6e054554480d51d",
    "cli/general2/hard": "9f58b2767ef715c01a300d3ad87d4d37d48029fe74ae2e976a9eb4be4dd5db1b",
    "cli/general2/normal": "dc9ffc3712a57e53a806213bccea3aaa45a9b8c7ce2d7220c55fdac4272dd9ad",
    "sp/grp/bogus/ambush": "29d1edb606cacd00cb1faeb57989336e4978f83cb1e05ac0cf1f613e7c344af9",
    "sp/grp/bogus/empty": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/bogus/field": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/bogus/field_att": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/bogus/field_def": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/bogus/fort_att": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/grp/bogus/fort_def": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/grp/bogus/naval": "c665f1eab9aff2e9bc0a977a73ab68d438f8fdcba1813af83422514eafd4ebcc",
    "sp/grp/bogus/none": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/bogus/settlement": "46dd1b61a782444fc4045a12207bc8eda5760c54f4e6e96d6620c86edaecfd4b",
    "sp/grp/bogus/siege": "bf5ca91ce204f0065e636ec03572954b9599bbf2f31049baa84364fffe8612a4",
    "sp/grp/bogus/siege_att": "f32274e12e0e7fae1f16066eb8d606a778f7c6893de84b43704a02a99dce70c8",
    "sp/grp/bogus/siege_def": "85bccb245e65281800920fc0fd404e356163e553e3a61c47b88cfd4b2d90bae4",
    "sp/grp/bogus/village": "46dd1b61a782444fc4045a12207bc8eda5760c54f4e6e96d6620c86edaecfd4b",
    "sp/grp/easy/ambush": "29d1edb606cacd00cb1faeb57989336e4978f83cb1e05ac0cf1f613e7c344af9",
    "sp/grp/easy/empty": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/easy/field": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/easy/field_att": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/easy/field_def": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/easy/fort_att": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/grp/easy/fort_def": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/grp/easy/naval": "c665f1eab9aff2e9bc0a977a73ab68d438f8fdcba1813af83422514eafd4ebcc",
    "sp/grp/easy/none": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/easy/settlement": "46dd1b61a782444fc4045a12207bc8eda5760c54f4e6e96d6620c86edaecfd4b",
    "sp/grp/easy/siege": "bf5ca91ce204f0065e636ec03572954b9599bbf2f31049baa84364fffe8612a4",
    "sp/grp/easy/siege_att": "f32274e12e0e7fae1f16066eb8d606a778f7c6893de84b43704a02a99dce70c8",
    "sp/grp/easy/siege_def": "85bccb245e65281800920fc0fd404e356163e553e3a61c47b88cfd4b2d90bae4",
    "sp/grp/easy/village": "46dd1b61a782444fc4045a12207bc8eda5760c54f4e6e96d6620c86edaecfd4b",
    "sp/grp/hard/ambush": "173da406c5a021df96261d0e7e78beca9657ea8b9903ba403637f41f8a73914e",
    "sp/grp/hard/empty": "385431455710dcd1afe77a638fad944a4071c23784625b61c318972fdf58dfcb",
    "sp/grp/hard/field": "385431455710dcd1afe77a638fad944a4071c23784625b61c318972fdf58dfcb",
    "sp/grp/hard/field_att": "385431455710dcd1afe77a638fad944a4071c23784625b61c318972fdf58dfcb",
    "sp/grp/hard/field_def": "385431455710dcd1afe77a638fad944a4071c23784625b61c318972fdf58dfcb",
    "sp/grp/hard/fort_att": "922288c3a45fea7206441be761023cb758ed78068a7838915b87d5f3d55ed8b3",
    "sp/grp/hard/fort_def": "922288c3a45fea7206441be761023cb758ed78068a7838915b87d5f3d55ed8b3",
    "sp/grp/hard/naval": "42e82787dc6f823ad3073a9b2e6df541aff829a79593e7b2579d69431eb7bfb6",
    "sp/grp/hard/none": "385431455710dcd1afe77a638fad944a4071c23784625b61c318972fdf58dfcb",
    "sp/grp/hard/settlement": "9f0ddcdb92f2b785a5fbabb6e1918a8e96e62572678bdaf1982a7434174eaea9",
    "sp/grp/hard/siege": "6f7553b784d3e7238eba360160928ae04affe4cc7503873c6ba4c56252b98c2c",
    "sp/grp/hard/siege_att": "df341d53e76526dbd7637934b009fec5e86d628d19699e253283a7a9f3fe6e95",
    "sp/grp/hard/siege_def": "a30bb436aa21b46010bf3935df620e6aa6e95d4c67ae0b527ffe22a96ba3afd7",
    "sp/grp/hard/village": "9f0ddcdb92f2b785a5fbabb6e1918a8e96e62572678bdaf1982a7434174eaea9",
    "sp/grp/normal/ambush": "29d1edb606cacd00cb1faeb57989336e4978f83cb1e05ac0cf1f613e7c344af9",
    "sp/grp/normal/empty": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/normal/field": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/normal/field_att": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/normal/field_def": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/normal/fort_att": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/grp/normal/fort_def": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/grp/normal/naval": "c665f1eab9aff2e9bc0a977a73ab68d438f8fdcba1813af83422514eafd4ebcc",
    "sp/grp/normal/none": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/normal/settlement": "46dd1b61a782444fc4045a12207bc8eda5760c54f4e6e96d6620c86edaecfd4b",
    "sp/grp/normal/siege": "bf5ca91ce204f0065e636ec03572954b9599bbf2f31049baa84364fffe8612a4",
    "sp/grp/normal/siege_att": "f32274e12e0e7fae1f16066eb8d606a778f7c6893de84b43704a02a99dce70c8",
    "sp/grp/normal/siege_def": "85bccb245e65281800920fc0fd404e356163e553e3a61c47b88cfd4b2d90bae4",
    "sp/grp/normal/village": "46dd1b61a782444fc4045a12207bc8eda5760c54f4e6e96d6620c86edaecfd4b",
    "sp/nogrp/bogus/ambush": "6ab061d670ed39eaf21c6faf87a795afed49e1b57fa9facb1c744df59bc4f292",
    "sp/nogrp/bogus/empty": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/bogus/field": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/bogus/field_att": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/bogus/field_def": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/bogus/fort_att": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/nogrp/bogus/fort_def": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/nogrp/bogus/naval": "c665f1eab9aff2e9bc0a977a73ab68d438f8fdcba1813af83422514eafd4ebcc",
    "sp/nogrp/bogus/none": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/bogus/settlement": "46dd1b61a782444fc4045a12207bc8eda5760c54f4e6e96d6620c86edaecfd4b",
    "sp/nogrp/bogus/siege": "bf5ca91ce204f0065e636ec03572954b9599bbf2f31049baa84364fffe8612a4",
    "sp/nogrp/bogus/siege_att": "f32274e12e0e7fae1f16066eb8d606a778f7c6893de84b43704a02a99dce70c8",
    "sp/nogrp/bogus/siege_def": "85bccb245e65281800920fc0fd404e356163e553e3a61c47b88cfd4b2d90bae4",
    "sp/nogrp/bogus/village": "46dd1b61a782444fc4045a12207bc8eda5760c54f4e6e96d6620c86edaecfd4b",
    "sp/nogrp/easy/ambush": "6ab061d670ed39eaf21c6faf87a795afed49e1b57fa9facb1c744df59bc4f292",
    "sp/nogrp/easy/empty": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/easy/field": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/easy/field_att": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/easy/field_def": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/easy/fort_att": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/nogrp/easy/fort_def": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/nogrp/easy/naval": "c665f1eab9aff2e9bc0a977a73ab68d438f8fdcba1813af83422514eafd4ebcc",
    "sp/nogrp/easy/none": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/easy/settlement": "46dd1b61a782444fc4045a12207bc8eda5760c54f4e6e96d6620c86edaecfd4b",
    "sp/nogrp/easy/siege": "bf5ca91ce204f0065e636ec03572954b9599bbf2f31049baa84364fffe8612a4",
    "sp/nogrp/easy/siege_att": "f32274e12e0e7fae1f16066eb8d606a778f7c6893de84b43704a02a99dce70c8",
    "sp/nogrp/easy/siege_def": "85bccb245e65281800920fc0fd404e356163e553e3a61c47b88cfd4b2d90bae4",
    "sp/nogrp/easy/village": "46dd1b61a782444fc4045a12207bc8eda5760c54f4e6e96d6620c86edaecfd4b",
    "sp/nogrp/hard/ambush": "e6aadd086ad32ee1a6eba9168af7801870b71cf55c4a360a362efbc9f4fb4ebb",
    "sp/nogrp/hard/empty": "110a77ea100ec226dcfacc44d759117d481eed924b8af471ea9145ab3c9139ff",
    "sp/nogrp/hard/field": "110a77ea100ec226dcfacc44d759117d481eed924b8af471ea9145ab3c9139ff",
    "sp/nogrp/hard/field_att": "110a77ea100ec226dcfacc44d759117d481eed924b8af471ea9145ab3c9139ff",
    "sp/nogrp/hard/field_def": "110a77ea100ec226dcfacc44d759117d481eed924b8af471ea9145ab3c9139ff",
    "sp/nogrp/hard/fort_att": "922288c3a45fea7206441be761023cb758ed78068a7838915b87d5f3d55ed8b3",
    "sp/nogrp/hard/fort_def": "922288c3a45fea7206441be761023cb758ed78068a7838915b87d5f3d55ed8b3",
    "sp/nogrp/hard/naval": "42e82787dc6f823ad3073a9b2e6df541aff829a79593e7b2579d69431eb7bfb6",
    "sp/nogrp/hard/none": "110a77ea100ec226dcfacc44d759117d481eed924b8af471ea9145ab3c9139ff",
    "sp/nogrp/hard/settlement": "9f0ddcdb92f2b785a5fbabb6e1918a8e96e62572678bdaf1982a7434174eaea9",
    "sp/nogrp/hard/siege": "6f7553b784d3e7238eba360160928ae04affe4cc7503873c6ba4c56252b98c2c",
    "sp/nogrp/hard/siege_att": "df341d53e76526dbd7637934b009fec5e86d628d19699e253283a7a9f3fe6e95",
    "sp/nogrp/hard/siege_def": "a30bb436aa21b46010bf3935df620e6aa6e95d4c67ae0b527ffe22a96ba3afd7",
    "sp/nogrp/hard/village": "9f0ddcdb92f2b785a5fbabb6e1918a8e96e62572678bdaf1982a7434174eaea9",
    "sp/nogrp/normal/ambush": "6ab061d670ed39eaf21c6faf87a795afed49e1b57fa9facb1c744df59bc4f292",
    "sp/nogrp/normal/empty": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/normal/field": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/normal/field_att": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/normal/field_def": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/normal/fort_att": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/nogrp/normal/fort_def": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/nogrp/normal/naval": "c665f1eab9aff2e9bc0a977a73ab68d438f8fdcba1813af83422514eafd4ebcc",
    "sp/nogrp/normal/none": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/normal/settlement": "46dd1b61a782444fc4045a12207bc8eda5760c54f4e6e96d6620c86edaecfd4b",
    "sp/nogrp/normal/siege": "bf5ca91ce204f0065e636ec03572954b9599bbf2f31049baa84364fffe8612a4",
    "sp/nogrp/normal/siege_att": "f32274e12e0e7fae1f16066eb8d606a778f7c6893de84b43704a02a99dce70c8",
    "sp/nogrp/normal/siege_def": "85bccb245e65281800920fc0fd404e356163e553e3a61c47b88cfd4b2d90bae4",
    "sp/nogrp/normal/village": "46dd1b61a782444fc4045a12207bc8eda5760c54f4e6e96d6620c86edaecfd4b",
}

EXPECT_T = {
    "cli/general/easy": "404b3bcffbc93e56ecbf9dc4929e45d9cc9248533295af2e62b78ee4e5d1ce58",
    "cli/general/hard": "ffc5597d713690edf6b3b978dc54e6f730327d6c6f6a76183f3e3223b0ecc7f7",
    "cli/general/normal": "0265b7107caf028f41dddea36c957c622d8c01c9bc2affa2acdf45b351070e42",
    "cli/general2/easy": "14ec2692d0079ed9f782d729aef41298d4e2d91b18982c0be6e054554480d51d",
    "cli/general2/hard": "9f58b2767ef715c01a300d3ad87d4d37d48029fe74ae2e976a9eb4be4dd5db1b",
    "cli/general2/normal": "dc9ffc3712a57e53a806213bccea3aaa45a9b8c7ce2d7220c55fdac4272dd9ad",
    "sp/grp/bogus/ambush": "29d1edb606cacd00cb1faeb57989336e4978f83cb1e05ac0cf1f613e7c344af9",
    "sp/grp/bogus/empty": "4605ddff8534d4707d36f0a1d54681de0dd453e2fbfc9d445c4dc01f95144f06",
    "sp/grp/bogus/field": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/bogus/field_att": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/bogus/field_def": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/bogus/fort_att": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/grp/bogus/fort_def": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/grp/bogus/naval": "c665f1eab9aff2e9bc0a977a73ab68d438f8fdcba1813af83422514eafd4ebcc",
    "sp/grp/bogus/none": "4605ddff8534d4707d36f0a1d54681de0dd453e2fbfc9d445c4dc01f95144f06",
    "sp/grp/bogus/settlement": "9eae0ab3db298e940e6aec20dd79c8a63b79e08a3ec554062f83d2a5608fbdea",
    "sp/grp/bogus/siege": "b09ff3eb73932a9077b23f80550504f2b7f10582b514490f75ec4b572edf9062",
    "sp/grp/bogus/siege_att": "72fa020c29bebccc04c1d7ee90dbb9390c5b93a48ffc8d823bb321c16dc74d44",
    "sp/grp/bogus/siege_def": "e3e22e42c3415d6a9cc8aa500a18d895fc376361047db35ba12b85a6fd71563d",
    "sp/grp/bogus/village": "9eae0ab3db298e940e6aec20dd79c8a63b79e08a3ec554062f83d2a5608fbdea",
    "sp/grp/easy/ambush": "29d1edb606cacd00cb1faeb57989336e4978f83cb1e05ac0cf1f613e7c344af9",
    "sp/grp/easy/empty": "4605ddff8534d4707d36f0a1d54681de0dd453e2fbfc9d445c4dc01f95144f06",
    "sp/grp/easy/field": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/easy/field_att": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/easy/field_def": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/easy/fort_att": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/grp/easy/fort_def": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/grp/easy/naval": "c665f1eab9aff2e9bc0a977a73ab68d438f8fdcba1813af83422514eafd4ebcc",
    "sp/grp/easy/none": "4605ddff8534d4707d36f0a1d54681de0dd453e2fbfc9d445c4dc01f95144f06",
    "sp/grp/easy/settlement": "9eae0ab3db298e940e6aec20dd79c8a63b79e08a3ec554062f83d2a5608fbdea",
    "sp/grp/easy/siege": "b09ff3eb73932a9077b23f80550504f2b7f10582b514490f75ec4b572edf9062",
    "sp/grp/easy/siege_att": "72fa020c29bebccc04c1d7ee90dbb9390c5b93a48ffc8d823bb321c16dc74d44",
    "sp/grp/easy/siege_def": "e3e22e42c3415d6a9cc8aa500a18d895fc376361047db35ba12b85a6fd71563d",
    "sp/grp/easy/village": "9eae0ab3db298e940e6aec20dd79c8a63b79e08a3ec554062f83d2a5608fbdea",
    "sp/grp/hard/ambush": "173da406c5a021df96261d0e7e78beca9657ea8b9903ba403637f41f8a73914e",
    "sp/grp/hard/empty": "3560154dae4e5a5925d842c50cb9c7ebd0aa46938e8ca3cf2fa021ae8435af4c",
    "sp/grp/hard/field": "385431455710dcd1afe77a638fad944a4071c23784625b61c318972fdf58dfcb",
    "sp/grp/hard/field_att": "385431455710dcd1afe77a638fad944a4071c23784625b61c318972fdf58dfcb",
    "sp/grp/hard/field_def": "385431455710dcd1afe77a638fad944a4071c23784625b61c318972fdf58dfcb",
    "sp/grp/hard/fort_att": "922288c3a45fea7206441be761023cb758ed78068a7838915b87d5f3d55ed8b3",
    "sp/grp/hard/fort_def": "922288c3a45fea7206441be761023cb758ed78068a7838915b87d5f3d55ed8b3",
    "sp/grp/hard/naval": "42e82787dc6f823ad3073a9b2e6df541aff829a79593e7b2579d69431eb7bfb6",
    "sp/grp/hard/none": "3560154dae4e5a5925d842c50cb9c7ebd0aa46938e8ca3cf2fa021ae8435af4c",
    "sp/grp/hard/settlement": "354b04452e39d7e9106c276c3bea5b8a431870ad842bb844caf53dacdb6f40ad",
    "sp/grp/hard/siege": "1a71406ca1f418b00f5d005cd81161db89a27620d18d79aaa6a2a32438fb3747",
    "sp/grp/hard/siege_att": "474839c0626dbccb4f0efacea17c11249b85c9f3d20421d87c0753d64e90de11",
    "sp/grp/hard/siege_def": "28d81d2fef123c94cd137f8afb3cd7dde2b446e9971db2b25609d99be8aa501b",
    "sp/grp/hard/village": "354b04452e39d7e9106c276c3bea5b8a431870ad842bb844caf53dacdb6f40ad",
    "sp/grp/normal/ambush": "29d1edb606cacd00cb1faeb57989336e4978f83cb1e05ac0cf1f613e7c344af9",
    "sp/grp/normal/empty": "4605ddff8534d4707d36f0a1d54681de0dd453e2fbfc9d445c4dc01f95144f06",
    "sp/grp/normal/field": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/normal/field_att": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/normal/field_def": "bf0c47831011acaab0fa6de1b4b96269bc7618226b67fa7dbf2dd7315baa6963",
    "sp/grp/normal/fort_att": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/grp/normal/fort_def": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/grp/normal/naval": "c665f1eab9aff2e9bc0a977a73ab68d438f8fdcba1813af83422514eafd4ebcc",
    "sp/grp/normal/none": "4605ddff8534d4707d36f0a1d54681de0dd453e2fbfc9d445c4dc01f95144f06",
    "sp/grp/normal/settlement": "9eae0ab3db298e940e6aec20dd79c8a63b79e08a3ec554062f83d2a5608fbdea",
    "sp/grp/normal/siege": "b09ff3eb73932a9077b23f80550504f2b7f10582b514490f75ec4b572edf9062",
    "sp/grp/normal/siege_att": "72fa020c29bebccc04c1d7ee90dbb9390c5b93a48ffc8d823bb321c16dc74d44",
    "sp/grp/normal/siege_def": "e3e22e42c3415d6a9cc8aa500a18d895fc376361047db35ba12b85a6fd71563d",
    "sp/grp/normal/village": "9eae0ab3db298e940e6aec20dd79c8a63b79e08a3ec554062f83d2a5608fbdea",
    "sp/nogrp/bogus/ambush": "6ab061d670ed39eaf21c6faf87a795afed49e1b57fa9facb1c744df59bc4f292",
    "sp/nogrp/bogus/empty": "265c6df4323079590954ee5c8d1fa7e0b3c4bf72d1e9af0afb0835d1e51c00d5",
    "sp/nogrp/bogus/field": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/bogus/field_att": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/bogus/field_def": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/bogus/fort_att": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/nogrp/bogus/fort_def": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/nogrp/bogus/naval": "c665f1eab9aff2e9bc0a977a73ab68d438f8fdcba1813af83422514eafd4ebcc",
    "sp/nogrp/bogus/none": "265c6df4323079590954ee5c8d1fa7e0b3c4bf72d1e9af0afb0835d1e51c00d5",
    "sp/nogrp/bogus/settlement": "9eae0ab3db298e940e6aec20dd79c8a63b79e08a3ec554062f83d2a5608fbdea",
    "sp/nogrp/bogus/siege": "b09ff3eb73932a9077b23f80550504f2b7f10582b514490f75ec4b572edf9062",
    "sp/nogrp/bogus/siege_att": "72fa020c29bebccc04c1d7ee90dbb9390c5b93a48ffc8d823bb321c16dc74d44",
    "sp/nogrp/bogus/siege_def": "e3e22e42c3415d6a9cc8aa500a18d895fc376361047db35ba12b85a6fd71563d",
    "sp/nogrp/bogus/village": "9eae0ab3db298e940e6aec20dd79c8a63b79e08a3ec554062f83d2a5608fbdea",
    "sp/nogrp/easy/ambush": "6ab061d670ed39eaf21c6faf87a795afed49e1b57fa9facb1c744df59bc4f292",
    "sp/nogrp/easy/empty": "265c6df4323079590954ee5c8d1fa7e0b3c4bf72d1e9af0afb0835d1e51c00d5",
    "sp/nogrp/easy/field": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/easy/field_att": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/easy/field_def": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/easy/fort_att": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/nogrp/easy/fort_def": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/nogrp/easy/naval": "c665f1eab9aff2e9bc0a977a73ab68d438f8fdcba1813af83422514eafd4ebcc",
    "sp/nogrp/easy/none": "265c6df4323079590954ee5c8d1fa7e0b3c4bf72d1e9af0afb0835d1e51c00d5",
    "sp/nogrp/easy/settlement": "9eae0ab3db298e940e6aec20dd79c8a63b79e08a3ec554062f83d2a5608fbdea",
    "sp/nogrp/easy/siege": "b09ff3eb73932a9077b23f80550504f2b7f10582b514490f75ec4b572edf9062",
    "sp/nogrp/easy/siege_att": "72fa020c29bebccc04c1d7ee90dbb9390c5b93a48ffc8d823bb321c16dc74d44",
    "sp/nogrp/easy/siege_def": "e3e22e42c3415d6a9cc8aa500a18d895fc376361047db35ba12b85a6fd71563d",
    "sp/nogrp/easy/village": "9eae0ab3db298e940e6aec20dd79c8a63b79e08a3ec554062f83d2a5608fbdea",
    "sp/nogrp/hard/ambush": "e6aadd086ad32ee1a6eba9168af7801870b71cf55c4a360a362efbc9f4fb4ebb",
    "sp/nogrp/hard/empty": "b41432d3445d47aad3b3f92669eab545ee7e8543cdb923753d1c33535f6bf79e",
    "sp/nogrp/hard/field": "110a77ea100ec226dcfacc44d759117d481eed924b8af471ea9145ab3c9139ff",
    "sp/nogrp/hard/field_att": "110a77ea100ec226dcfacc44d759117d481eed924b8af471ea9145ab3c9139ff",
    "sp/nogrp/hard/field_def": "110a77ea100ec226dcfacc44d759117d481eed924b8af471ea9145ab3c9139ff",
    "sp/nogrp/hard/fort_att": "922288c3a45fea7206441be761023cb758ed78068a7838915b87d5f3d55ed8b3",
    "sp/nogrp/hard/fort_def": "922288c3a45fea7206441be761023cb758ed78068a7838915b87d5f3d55ed8b3",
    "sp/nogrp/hard/naval": "42e82787dc6f823ad3073a9b2e6df541aff829a79593e7b2579d69431eb7bfb6",
    "sp/nogrp/hard/none": "b41432d3445d47aad3b3f92669eab545ee7e8543cdb923753d1c33535f6bf79e",
    "sp/nogrp/hard/settlement": "354b04452e39d7e9106c276c3bea5b8a431870ad842bb844caf53dacdb6f40ad",
    "sp/nogrp/hard/siege": "1a71406ca1f418b00f5d005cd81161db89a27620d18d79aaa6a2a32438fb3747",
    "sp/nogrp/hard/siege_att": "474839c0626dbccb4f0efacea17c11249b85c9f3d20421d87c0753d64e90de11",
    "sp/nogrp/hard/siege_def": "28d81d2fef123c94cd137f8afb3cd7dde2b446e9971db2b25609d99be8aa501b",
    "sp/nogrp/hard/village": "354b04452e39d7e9106c276c3bea5b8a431870ad842bb844caf53dacdb6f40ad",
    "sp/nogrp/normal/ambush": "6ab061d670ed39eaf21c6faf87a795afed49e1b57fa9facb1c744df59bc4f292",
    "sp/nogrp/normal/empty": "265c6df4323079590954ee5c8d1fa7e0b3c4bf72d1e9af0afb0835d1e51c00d5",
    "sp/nogrp/normal/field": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/normal/field_att": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/normal/field_def": "e12d64d77a8e5b0ca63aba64aa300f36b55378b76a1940ee425a9702754e8cf5",
    "sp/nogrp/normal/fort_att": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/nogrp/normal/fort_def": "b5f6378b48ca3a72a1b9fad721147a09916b42c5f32db0d178234e08d207077b",
    "sp/nogrp/normal/naval": "c665f1eab9aff2e9bc0a977a73ab68d438f8fdcba1813af83422514eafd4ebcc",
    "sp/nogrp/normal/none": "265c6df4323079590954ee5c8d1fa7e0b3c4bf72d1e9af0afb0835d1e51c00d5",
    "sp/nogrp/normal/settlement": "9eae0ab3db298e940e6aec20dd79c8a63b79e08a3ec554062f83d2a5608fbdea",
    "sp/nogrp/normal/siege": "b09ff3eb73932a9077b23f80550504f2b7f10582b514490f75ec4b572edf9062",
    "sp/nogrp/normal/siege_att": "72fa020c29bebccc04c1d7ee90dbb9390c5b93a48ffc8d823bb321c16dc74d44",
    "sp/nogrp/normal/siege_def": "e3e22e42c3415d6a9cc8aa500a18d895fc376361047db35ba12b85a6fd71563d",
    "sp/nogrp/normal/village": "9eae0ab3db298e940e6aec20dd79c8a63b79e08a3ec554062f83d2a5608fbdea",
}


fails = []


def check(name, ok, info=""):
    print(("PASS  " if ok else "FAIL  ") + name + ("" if ok else "  " + str(info)))
    if not ok:
        fails.append(name)


def bad_keys(texts, expect):
    return [k for k in sorted(texts) if hashlib.sha256(texts[k].encode("utf-8")).hexdigest() != expect.get(k)] \
        + [k for k in expect if k not in texts]


if __name__ == "__main__":
    import re
    import sys

    import twai_promptnum as PN
    # 1. snapshot with only the prompt modules loaded (twai_tactics not loaded yet: the placeholders use the fallback text)
    loaded_before = "twai_tactics" in sys.modules
    texts = build_all()
    check("1 all %d system prompts (levels x battle kinds x group prompt on and off, CLI builders) are byte identical to the "
          "prompts before P3" % len(EXPECT), not bad_keys(texts, EXPECT) and not loaded_before, bad_keys(texts, EXPECT)[:3])
    # 2. the same with twai_tactics loaded (as in a battle: the placeholders take the live constants; SN3b notes differ by state)
    import twai_tactics as T
    texts = build_all()
    check("2 the same with twai_tactics loaded (live constants), byte identical to the prompts before P3 in that state",
          not bad_keys(texts, EXPECT_T), bad_keys(texts, EXPECT_T)[:3])
    # 3. the registry
    pat = re.compile(r"\{\{([A-Z0-9_]+)\}\}")
    used = {}
    for f in sorted(os.listdir(HERE)):
        if f.endswith(".md"):
            with open(os.path.join(HERE, f), encoding="utf-8") as fh:
                for n in pat.findall(fh.read()):
                    used.setdefault(n, []).append(f)
    check("3 every placeholder in a prompt file is in the registry, every registry name is used in a prompt file",
          set(used) == set(PN.REG), (set(used) ^ set(PN.REG)))
    badreg = []
    for n, (mod, attr, old) in PN.REG.items():
        m = __import__(mod)
        v = getattr(m, attr, None)
        if not isinstance(v, (int, float)) or "%g" % float(v) != old:
            badreg.append((n, v, old))
    check("4 each registry constant exists and its value written as %%g equals the pre-P3 text kept as the fallback (%d names)"
          % len(PN.REG), not badreg, badreg)
    check("5 no built prompt keeps a {{NAME}} placeholder", not [k for k, v in texts.items() if pat.search(v)])
    # 6. a retuned constant reaches the prompt
    saved = (T.DIRECTIVE_CALM_S, T.SIEGE_WALL_HEIGHT_M)
    T.DIRECTIVE_CALM_S, T.SIEGE_WALL_HEIGHT_M = 15, 9.5
    try:
        field = SP.build_system_prompt("normal", {"kind": "field"}, HERE)[0]
        siege = SP.build_system_prompt("normal", {"kind": "siege", "ai": "defender"}, HERE)[0]
    finally:
        T.DIRECTIVE_CALM_S, T.SIEGE_WALL_HEIGHT_M = saved
    check("6 a retuned DIRECTIVE_CALM_S and SIEGE_WALL_HEIGHT_M show in the built prompts",
          "less than 15 s ago" in field and "when the 15 s are over" in field and "at least 9.5 m higher" in siege)
    # 7. fill itself
    class Bad:
        pass
    keep = T.DIRECTIVE_CALM_S
    T.DIRECTIVE_CALM_S = Bad()
    try:
        r = PN.fill("a {{DIRECTIVE_CALM_S}} b {{NO_SUCH_NAME}} c {x} {{lower}}")
    finally:
        T.DIRECTIVE_CALM_S = keep
    check("7 fill: an unreadable constant gives the old text, an unknown name stays, other braces stay",
          r == "a 12 b {{NO_SUCH_NAME}} c {x} {{lower}}", r)
    check("8 fill writes 12, 1.3, 8, 0.8 as %g (no .0)", PN.fill("{{DIRECTIVE_CALM_S}} {{CH1_ARMY_R}} {{SIEGE_WALL_HEIGHT_M}} {{DEFEND_AT}}") == "12 1.3 8 0.8")
    if fails:
        print("RESULT p3prompt: %d FAILED" % len(fails))
        raise SystemExit(len(fails))
    print("RESULT p3prompt: OK (0 errors)")
