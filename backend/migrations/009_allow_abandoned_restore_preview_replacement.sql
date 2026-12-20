-- An abandoned preview must not permanently lock a superseded publication.
-- Once an acknowledgement exists, the original staff binding remains enforced.
CREATE OR REPLACE FUNCTION public.preview_restore_publication(
    p_publication_id uuid,
    p_publication_sha256 text,
    p_staff_id uuid
)
RETURNS public.publication_restore_reviews
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, auth
AS $$
DECLARE
    selected_publication public.publications;
    restore_review public.publication_restore_reviews;
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM auth.users
        WHERE id = p_staff_id
          AND raw_app_meta_data ->> 'staff' = 'true'
    ) THEN
        RAISE EXCEPTION 'Restore preview requires authorised staff' USING ERRCODE = '42501';
    END IF;

    SELECT * INTO selected_publication
    FROM public.publications
    WHERE id = p_publication_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Publication for restore preview was not found' USING ERRCODE = 'P0002';
    END IF;
    IF selected_publication.status <> 'superseded' THEN
        RAISE EXCEPTION 'Only a superseded publication can receive a restore preview' USING ERRCODE = '23514';
    END IF;
    IF selected_publication.sha256 <> p_publication_sha256 THEN
        RAISE EXCEPTION 'The restore preview hash does not match the publication' USING ERRCODE = '23514';
    END IF;

    SELECT * INTO restore_review
    FROM public.publication_restore_reviews
    WHERE publication_id = p_publication_id
    FOR UPDATE;

    -- A preview without an acknowledgement is abandoned/review-in-progress and
    -- may be replaced by another authorised staff member. An acknowledgement
    -- permanently binds the review to its staff member.
    IF FOUND
       AND restore_review.reviewed_by IS NOT NULL
       AND restore_review.reviewed_by IS DISTINCT FROM p_staff_id THEN
        RAISE EXCEPTION 'The restore review belongs to another staff member' USING ERRCODE = '23514';
    END IF;

    INSERT INTO public.publication_restore_reviews (
        publication_id, publication_sha256, reviewed_by, reviewed_at,
        previewed_by, previewed_at
    )
    VALUES (
        p_publication_id, p_publication_sha256, NULL, NULL,
        p_staff_id, now()
    )
    ON CONFLICT (publication_id) DO UPDATE
    SET publication_sha256 = EXCLUDED.publication_sha256,
        reviewed_by = NULL,
        reviewed_at = NULL,
        previewed_by = EXCLUDED.previewed_by,
        previewed_at = EXCLUDED.previewed_at
    RETURNING * INTO restore_review;

    RETURN restore_review;
END;
$$;

REVOKE ALL ON FUNCTION public.preview_restore_publication(uuid, text, uuid) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.preview_restore_publication(uuid, text, uuid) TO service_role;
