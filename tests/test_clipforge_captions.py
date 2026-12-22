def test_verified_audio_corrects_a_low_confidence_phrase_without_moving_other_words():
    from clipforge_captions import reconcile
    words = [dict(word=t, start=i, end=i+1, probability=prob)
             for i, (t, prob) in enumerate([(" The", .9), (" pass", .4), (" word.", .5),
                                            (" Go", .95), (" now.", .99)])]
    transcript = {"language": "en", "segments": [
        {"start": 0, "end": 3, "text": " The pass word.", "words": words[:3]},
        {"start": 3, "end": 5, "text": " Go now.", "words": words[3:]}]}
    checked = [words[0], dict(word=" password,", start=1.1, end=2.95, probability=.98),
               words[3], dict(word=" home.", start=4, end=5, probability=.82)]
    assert reconcile(transcript, 0, 5, checked) == 1
    assert transcript["text"] == "The password. Go now."
    first, second = transcript["segments"]
    assert first["text"].strip() == "The password."
    assert first["words"][1]["start"] == 1 and first["words"][1]["end"] == 3
    assert second["words"] == words[3:]


def test_caption_review_does_not_insert_missing_speech_or_rewrite_numbers():
    from clipforge_captions import reconcile
    words = [dict(word=t, start=i, end=i+1, probability=.4)
             for i,t in enumerate([" At", " 12", " sharp."])]
    transcript = {"language": "en", "segments": [
        {"start": 0, "end": 3, "text": " At 12 sharp.", "words": words}]}
    checked = [words[0], dict(word=" 14", start=1, end=2, probability=.99), words[2],
               dict(word=" Tomorrow.", start=3, end=4, probability=1)]
    assert reconcile(transcript, 0, 4, checked) == 0
    assert transcript["segments"][0]["text"] == " At 12 sharp."


def test_caption_alignment_stays_within_the_sentence_when_fillers_disappear():
    from clipforge_captions import reconcile
    words = [dict(word=t, start=i, end=i+1, probability=.45)
             for i, t in enumerate([" A", " stair", " way.", " Um,", " and", " way", " up."])]
    transcript = {"segments": [
        {"text": " A stair way.", "words": words[:3]},
        {"text": " Um, and way up.", "words": words[3:]}]}
    checked = [words[0], dict(word=" staircase.", start=1.1, end=2.95, probability=.99),
               *words[4:]]
    assert reconcile(transcript, 0, 7, checked) == 1
    assert transcript["text"] == "A staircase. Um, and way up."


def test_review_leaves_confident_or_poorly_aligned_words_intact():
    from clipforge_captions import reconcile
    words = [dict(word=" green", start=0, end=1, probability=.90),
             dict(word=" and", start=1, end=2, probability=.99),
             dict(word=" blue.", start=2, end=3, probability=.32)]
    transcript = {"segments": [{"text": " green and blue.", "words": words}]}
    checked = [dict(word=" red", start=0, end=1, probability=.99), words[1],
               dict(word=" gold.", start=2.6, end=3, probability=.99)]
    assert reconcile(transcript, 0, 3, checked) == 0
    assert transcript["segments"][0]["text"] == " green and blue."
