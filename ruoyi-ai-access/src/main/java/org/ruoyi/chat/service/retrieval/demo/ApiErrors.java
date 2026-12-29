package org.ruoyi.chat.service.retrieval.demo;

import java.util.Map;
import org.springframework.dao.DataAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.MissingServletRequestParameterException;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;

@RestControllerAdvice
class ApiErrors {
    @ExceptionHandler(SecurityException.class) @ResponseStatus(HttpStatus.NOT_FOUND)
    Map<String,String> denied() {return Map.of("error","knowledge_not_found");}
    @ExceptionHandler(KnowledgeService.StaleRevisionException.class) @ResponseStatus(HttpStatus.CONFLICT)
    Map<String,String> conflict() {return Map.of("error","stale_revision");}
    @ExceptionHandler({IllegalArgumentException.class,MethodArgumentNotValidException.class,
        HttpMessageNotReadableException.class,MissingServletRequestParameterException.class,MethodArgumentTypeMismatchException.class})
    @ResponseStatus(HttpStatus.BAD_REQUEST)
    Map<String,String> invalid() {return Map.of("error","invalid_request");}
    @ExceptionHandler(DataAccessException.class) @ResponseStatus(HttpStatus.SERVICE_UNAVAILABLE)
    Map<String,String> unavailable() {return Map.of("error","database_unavailable");}
}
